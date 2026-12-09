# -*- coding: utf-8 -*-
"""
Chat Domain Service.
Coordinates user queries, student context resolution, agent reasoning,
standardized structured answer formatting, and multi-tenant persistence.
"""

import contextvars
import logging
import re
import secrets
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from typing import Dict, Any, Optional, List

from neev_backend.config.settings import settings
from neev_backend.core import metrics
from neev_backend.core.interfaces.repository_interface import IChatRepository, IProfileRepository, IUserRepository
from neev_backend.core.interfaces.auth_interface import ITokenProvider
from neev_backend.core.interfaces.chat_interface import IContextBuilder
from neev_backend.services.chat import guardrails

logger = logging.getLogger("neev.chat")
GUEST_ID = "guest"

# Bounded pool so a slow/hung pipeline cannot exhaust the server's request threads.
_CHAT_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="chat")


def _format_evidence_as_answer(
    res: Dict[str, Any],
    student_context: Optional[Dict[str, Any]] = None
) -> str:
    """Convert raw evidence text into a clean, readable structured Markdown answer."""
    matched = res.get("matched_college") or "Institute Record"
    code = res.get("institute_code")
    raw_ev = (res.get("evidence") or "").strip()

    header = f"### {matched}" + (f" (Code: `{code}`)" if code else "")
    lines: List[str] = [header, ""]

    # Attach verified FRA fee & NIRF placement snapshot if available for this institute code
    if code:
        try:
            from scripts.college_metrics_service import CollegeMetricsService
            cms = CollegeMetricsService.get_instance()
            m_info = cms.get_metrics_for_code(str(code))
            if m_info:
                fee_d = m_info.get("fee_data") or {}
                plc_d = m_info.get("placement_data") or {}
                ann_fee = fee_d.get("total_annual_fee") or fee_d.get("annual_tuition_fee")
                med_pkg = plc_d.get("median_package") or plc_d.get("average_package")
                naac = fee_d.get("naac_grade")
                meta_parts = []
                if ann_fee:
                    meta_parts.append(f"**FRA Fee:** Rs. {ann_fee:,.0f}/yr")
                if med_pkg:
                    meta_parts.append(f"**Median CTC:** Rs. {med_pkg/100000:.2f} LPA")
                if naac:
                    meta_parts.append(f"**NAAC:** {naac}")
                if meta_parts:
                    lines.append(" | ".join(meta_parts))
                    lines.append("")
        except Exception:
            pass

    parsed_facts: List[str] = []
    citations: List[str] = []

    for raw_line in raw_ev.splitlines():
        line = raw_line.strip()
        if not line or line.endswith("EVIDENCE:") or line.startswith("--- Personalized"):
            continue
        # Extract leading [EVIDENCE_ID] tag cleanly
        m = re.match(r"^\[([^\]]+)\]\s*(.+)$", line)
        if m:
            ev_id, body = m.group(1), m.group(2)
            if ev_id not in citations:
                citations.append(ev_id)
            parsed_facts.append(f"- {body}")
        else:
            parsed_facts.append(f"- {line}")

    if parsed_facts:
        lines.append("**Verified Facts & Cutoffs**")
        lines.extend(parsed_facts[:12])
        if len(parsed_facts) > 12:
            lines.append(f"- *...and {len(parsed_facts) - 12} additional verified records.*")
        lines.append("")

    if student_context:
        pct = student_context.get("percentile") or student_context.get("percentage")
        cat = student_context.get("category")
        if pct or cat:
            lines.append("**Your Applied Profile**")
            parts = []
            if pct is not None:
                parts.append(f"Score: {float(pct):.2f}%")
            if cat:
                parts.append(f"Category: {cat}")
            lines.append(f"- {' | '.join(parts)}")
            lines.append("")

    if citations:
        lines.append("**Official Source References**")
        lines.append(f"- Evidence IDs: `{'`, `'.join(citations[:5])}`")
        lines.append("")

    lines.append("*Decision-support only based on official Maharashtra CET Cell CAP & FRA records.*")
    return "\n".join(lines)


def _build_structured_answer(
    res: Optional[Dict[str, Any]],
    display_text: str,
    query: str,
    student_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Produce a consistent structured answer envelope for both Web and Expo Mobile UIs."""
    r = res if isinstance(res, dict) else {}
    shortlist = r.get("shortlist") or []
    intent = r.get("intent") or "info"
    status_val = r.get("status") or "answered"
    parsed_prof = r.get("parsed_student_profile") or {}

    profile_applied: Dict[str, Any] = {}
    pct = parsed_prof.get("percentile") or (student_context or {}).get("percentile") or (student_context or {}).get("percentage")
    cat = parsed_prof.get("category") or (student_context or {}).get("category")
    loc = parsed_prof.get("location") or r.get("geographic_scope") or (student_context or {}).get("district")
    branches = parsed_prof.get("preferred_branches") or (student_context or {}).get("preferred_branches") or []

    if pct is not None:
        profile_applied["percentile"] = pct
    if parsed_prof.get("merit_rank"):
        profile_applied["merit_rank"] = parsed_prof.get("merit_rank")
    if cat:
        profile_applied["category"] = cat
    if loc and loc != "Maharashtra":
        profile_applied["location"] = loc
    if branches:
        profile_applied["branches"] = branches

    tier_summary = {"reach": 0, "target": 0, "safety": 0, "total": len(shortlist)}
    for item in shortlist:
        t = str(item.get("tier") or "Target").lower()
        if "reach" in t:
            tier_summary["reach"] += 1
        elif "safe" in t or "attainable" in t:
            tier_summary["safety"] += 1
        else:
            tier_summary["target"] += 1

    # Title & concise headline summary
    if shortlist:
        title = r.get("matched_college") or f"Verified Shortlist ({len(shortlist)} Institutes)"
        summary = (
            f"Found {len(shortlist)} matching institutes"
            + (f" in {loc}" if loc else "")
            + (f" for {float(pct):.2f}%ile" if pct is not None else "")
            + (f" ({cat})" if cat else "")
            + f" — {tier_summary['reach']} Reach, {tier_summary['target']} Target, {tier_summary['safety']} Safety."
        )
    elif r.get("matched_college"):
        title = r["matched_college"]
        summary = display_text.splitlines()[0].lstrip("# ").strip() if display_text else title
    else:
        title = "Neev AI Guidance"
        summary = display_text.splitlines()[0].lstrip("# ").strip() if display_text else "Response ready."

    # Build clean structured sections from display_text (excluding giant pipe tables if shortlist cards exist)
    sections: List[Dict[str, Any]] = []
    current_heading = "Overview"
    current_items: List[str] = []
    for raw_line in (display_text or "").splitlines():
        line = raw_line.strip()
        if not line or line == "---":
            continue
        if shortlist and line.startswith("|"):
            # Skip raw Markdown matrix pipe lines when structured shortlist cards are already attached
            continue
        if line.startswith("#"):
            if current_items:
                sections.append({"heading": current_heading, "items": current_items})
                current_items = []
            current_heading = line.lstrip("# ").strip()
            continue
        if line.startswith("**") and line.endswith("**") and len(line) < 60:
            if current_items:
                sections.append({"heading": current_heading, "items": current_items})
                current_items = []
            current_heading = line.strip("* ").strip()
            continue
        cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
        cleaned = cleaned.lstrip("-• ").strip()
        if cleaned:
            current_items.append(cleaned)

    if current_items:
        sections.append({"heading": current_heading, "items": current_items})

    # Follow-up prompts tailored to response type
    if shortlist:
        follow_ups = [
            "Show 6-year cutoff trends",
            "Rank these by ROI",
            "Compare top 2 options",
            "Audit my option form",
        ]
    elif status_val == "needs_clarification":
        follow_ups = [
            "Suggest Pune Computer colleges for my percentile",
            "Compare COEP vs PICT for Computer Engineering",
            "Explain CAP Round 1 Freeze vs Float rules",
        ]
    else:
        follow_ups = [
            "Show multi-year cutoff trend",
            "Suggest similar colleges in my percentile range",
            "Show fee concessions and documents needed",
        ]

    citations = r.get("citations") or [
        "Maharashtra State CET Cell Official CAP Cutoff Bulletins",
        "Fee Regulating Authority (FRA) Maharashtra & NIRF Disclosures",
    ]
    warnings = r.get("warnings") or [
        "Decision-support estimates grounded in historical CAP records; not an admission guarantee."
    ]

    return {
        "format_version": "2.0",
        "intent": intent,
        "status": status_val,
        "title": title,
        "summary": summary,
        "profile_applied": profile_applied,
        "tier_summary": tier_summary if shortlist else None,
        "sections": sections[:8],
        "citations": citations,
        "disclaimer": warnings[0],
        "follow_ups": follow_ups,
    }


class ChatService:
    """Manages conversational student interactions with evidence-grounded AI reasoning.

    Concurrency: the Orchestrator keeps per-request conversation state on the
    instance, so calls are serialized with a lock (one chat pipeline at a time
    per worker process). Scale throughput with more worker processes/replicas.
    """

    def __init__(
        self,
        chat_repo: IChatRepository,
        profile_repo: IProfileRepository,
        user_repo: IUserRepository,
        token_provider: ITokenProvider,
        context_builder: IContextBuilder,
        orchestrator=None,
        cache=None,
    ):
        self.chat_repo = chat_repo
        self.profile_repo = profile_repo
        self.user_repo = user_repo
        self.token_provider = token_provider
        self.context_builder = context_builder
        self._orchestrator = orchestrator
        self._cache = cache
        self._orchestrator_lock = threading.Lock()
        self._init_lock = threading.Lock()

    @property
    def cache(self):
        if self._cache is None:
            try:
                from scripts.cache_service import get_cache_service
            except ImportError:  # pragma: no cover
                from cache_service import get_cache_service
            self._cache = get_cache_service()
        return self._cache

    @property
    def orchestrator(self):
        if self._orchestrator is None:
            with self._init_lock:
                if self._orchestrator is None:
                    self._orchestrator = self._build_orchestrator()
        return self._orchestrator

    def _build_orchestrator(self):
        try:
            from pathlib import Path
            from scripts.agents.orchestrator import Orchestrator
            from scripts.agents.cutoff_agent import CutoffAgent
            from scripts.agents.college_info_agent import CollegeInfoAgent

            base_dir = Path(__file__).resolve().parent.parent.parent.parent
            cutoffs_dir = base_dir / "cutoffs" / "phase3_final_staging"
            vector_index_dir = base_dir / "vector_index"

            cutoff_ag = CutoffAgent(cutoffs_dir) if cutoffs_dir.is_dir() else CutoffAgent()
            college_ag = None
            if vector_index_dir.is_dir():
                try:
                    snap_dir = Path.home() / ".cache" / "huggingface" / "hub" / "models--sentence-transformers--all-MiniLM-L6-v2" / "snapshots"
                    local_model = "sentence-transformers/all-MiniLM-L6-v2"
                    if snap_dir.is_dir():
                        for s in snap_dir.iterdir():
                            if s.is_dir():
                                local_model = str(s)
                                break
                    college_ag = CollegeInfoAgent(vector_index_dir, model=local_model)
                except Exception as e:
                    logger.warning("CollegeInfoAgent unavailable: %s", e)
            llm_call = None
            try:
                import urllib.request
                req = urllib.request.Request(f"{settings.OLLAMA_URL}/api/tags", method="GET")
                with urllib.request.urlopen(req, timeout=0.8) as resp:
                    if resp.status == 200:
                        from scripts.rag_pipeline import call_llm
                        llm_call = lambda sys_p, usr_p: call_llm(sys_p, usr_p, model="qwen2.5:7b",
                                                                 host=settings.OLLAMA_URL,
                                                                 timeout=float(settings.CHAT_TIMEOUT_SECONDS))
            except Exception:
                llm_call = None

            orch = Orchestrator(cutoff_ag, college_ag, llm_call=llm_call)
            logger.info("Orchestrator initialized", extra={"llm_enabled": llm_call is not None,
                                                           "vector_index": college_ag is not None})
            return orch
        except Exception as e:
            logger.exception("Orchestrator initialization failed: %s", e)
            return None

    def _run_orchestrator(self, query: str, student_context, session_id: str, user_id: str) -> Dict[str, Any]:
        timeout = settings.CHAT_TIMEOUT_SECONDS

        def _call():
            if not self._orchestrator_lock.acquire(timeout=timeout):
                raise TimeoutError("Chat engine is busy.")
            try:
                return self.orchestrator.answer(query, student_context=student_context,
                                                session_id=session_id, user_id=user_id)
            finally:
                self._orchestrator_lock.release()

        future = _CHAT_EXECUTOR.submit(contextvars.copy_context().run, _call)
        return future.result(timeout=timeout)

    def _resolve_identity(self, raw_token: Optional[str]) -> Optional[Dict[str, Any]]:
        if not raw_token:
            return None
        try:
            return self.token_provider.decode_token(raw_token)
        except Exception:
            return None

    def answer_query(
        self,
        query: str,
        user_id: str,
        raw_token: Optional[str] = None,
        session_id: Optional[str] = None,
        claims: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Answer a chat query.

        Identity comes ONLY from a verified token; a client-supplied ``user_id``
        is never trusted. Unauthenticated callers are guests: no profile is
        loaded, nothing is persisted, and conversation memory is keyed by an
        anonymous ``session_id`` (or is stateless when none is sent).
        """
        claims = claims or self._resolve_identity(raw_token)
        is_authenticated = bool(claims)
        effective_uid = claims["sub"] if claims else GUEST_ID

        # Input guardrails run before anything is logged, persisted, or sent to the LLM.
        verdict = guardrails.check_input(query, max_chars=settings.CHAT_MAX_QUERY_CHARS)
        clean_query = verdict.sanitized_query  # PII-redacted, normalised
        if not clean_query:
            from neev_backend.core.exceptions import ValidationError
            raise ValidationError("Empty query provided.")
        if not verdict.allowed:
            return self._guardrail_reply(verdict, effective_uid, is_authenticated)

        memory_sid = effective_uid if is_authenticated else (
            f"anon:{session_id}" if session_id else f"anon:{uuid.uuid4().hex}"
        )
        student_context = None

        profile_note = ""
        if is_authenticated:
            try:
                from neev_backend.services.profile.profile_service import (
                    ProfileUpdateError, apply_update, extract_update)
                try:
                    update = extract_update(clean_query)
                except ProfileUpdateError as exc:
                    update, profile_note = {}, f"I did not change your profile: {exc}"
                if update:
                    current = self.profile_repo.get_by_user_id(effective_uid) or {"user_id": effective_uid}
                    self.profile_repo.upsert(effective_uid, apply_update(current, update))
                    profile_note = "Profile updated: " + ", ".join(f"{k} = {v}" for k, v in update.items()) + "."
                    logger.info("profile_updated user=%s fields=%s", effective_uid, sorted(update))
            except Exception as e:
                logger.warning("Profile update skipped: %s", e)
            try:
                profile = self.profile_repo.get_by_user_id(effective_uid)
                user_rec = self.user_repo.get_by_id(effective_uid)
                if profile:
                    student_context = self.context_builder.build_context(
                        user_id=effective_uid, profile=profile, user_record=user_rec
                    )
            except Exception as e:
                logger.warning("Student context unavailable: %s", e)
            self.chat_repo.add_message(user_id=effective_uid, role="user", content=clean_query)

        res: Optional[Dict[str, Any]] = None
        status_val = "answered"
        matched_college = None
        evidence = ""
        display_text = "I am ready to help you analyze college cutoffs, admissions rules, and career streams."
        total_matches = 0
        candidates = []
        intent = "info"
        query_type = "single_college"
        started = time.perf_counter()

        if self.orchestrator:
            try:
                res = self._run_orchestrator(clean_query, student_context, memory_sid, effective_uid)
                status_val = res.get("status", "answered")
                matched_college = res.get("matched_college")
                evidence = res.get("evidence", "")
                message = res.get("message", "")
                total_matches = res.get("total_matches", 0)
                candidates = res.get("candidates", [])
                intent = res.get("intent", "info")
                query_type = res.get("query_type", "single_college")
                llm_answer = res.get("answer")

                if status_val == "llm_error" and evidence:
                    display_text = message + "\n\n" + _format_evidence_as_answer(res, student_context=student_context)
                elif message and not llm_answer:
                    display_text = message
                elif llm_answer and res.get("answer_source") == "llm":
                    display_text = self._guard_llm_answer(llm_answer, res, clean_query, student_context)
                elif llm_answer:
                    display_text = llm_answer
                elif evidence:
                    display_text = _format_evidence_as_answer(res, student_context=student_context)
                else:
                    display_text = "I could not locate specific historical records matching those exact parameters. Please try refining your college name, category, or branch."
            except (FuturesTimeout, TimeoutError):
                res = None
                status_val = "timeout"
                display_text = ("This question is taking longer than expected to analyse. "
                                "Please try again in a moment or narrow it down (college, branch, category).")
                logger.error("Chat pipeline timed out after %ss", settings.CHAT_TIMEOUT_SECONDS)
            except Exception:
                res = None
                status_val = "error"
                display_text = "Something went wrong while analysing your question. Please try again."
                logger.exception("Chat pipeline failed")
        else:
            status_val = "unavailable"

        duration = time.perf_counter() - started
        metrics.inc("neev_chat_requests_total", {"status": status_val, "intent": intent,
                                                 "authenticated": str(is_authenticated).lower()})
        metrics.observe("neev_chat_duration_seconds", duration, {"intent": intent})

        offer_pdf = False
        shortlist_data = []
        if isinstance(res, dict):
            offer_pdf = bool(res.get("offer_pdf", False))
            shortlist_data = res.get("shortlist", [])

        pdf_url = None
        if offer_pdf or shortlist_data:
            report_id = secrets.token_urlsafe(24)
            self.cache.set(
                f"report:{report_id}",
                {
                    "owner": effective_uid,
                    "shortlist": shortlist_data,
                    "query": clean_query,
                    "user_context": student_context or {"user_id": effective_uid},
                },
                ttl_seconds=settings.REPORT_TTL_SECONDS,
            )
            if offer_pdf:
                pdf_url = f"/api/chat/pdf/{report_id}"

        out = guardrails.check_output(display_text, evidence=evidence, question=clean_query)
        display_text = out.text
        if verdict.notices:
            display_text = "\n\n".join([*verdict.notices, display_text])

        structured_answer = _build_structured_answer(res, display_text, clean_query, student_context=student_context)
        if out.flags or verdict.pii_types:
            structured_answer["guardrails"] = {"output": out.flags, "input_pii_redacted": verdict.pii_types}

        if is_authenticated:
            self.chat_repo.add_message(
                user_id=effective_uid,
                role="assistant",
                content=display_text,
                status=status_val,
                matched_college=matched_college,
                evidence=evidence,
            )

        if profile_note:
            display_text = f"{profile_note}" + chr(10) * 2 + display_text
        return {
            "profile_note": profile_note or None,
            "success": status_val not in ("error", "timeout", "unavailable"),
            "status": status_val,
            "intent": intent,
            "query_type": query_type,
            "matched_college": matched_college,
            "total_matches": total_matches,
            "candidates": candidates,
            "message": display_text,
            "structured_answer": structured_answer,
            "raw_evidence": evidence,
            "offer_pdf": offer_pdf,
            "pdf_url": pdf_url,
            "shortlist": shortlist_data,
            "student_context_applied": bool(student_context),
            "personalized_for": student_context.get("name") if student_context else None,
        }

    # ------------------------------------------------------------ guardrails
    def _guard_llm_answer(self, llm_answer: str, res: Dict[str, Any], question: str,
                          student_context: Optional[Dict[str, Any]]) -> str:
        """Reject LLM answers that leak the prompt or cite figures absent from the evidence."""
        known = set()
        for key in ("percentile", "percentage"):
            v = (student_context or {}).get(key)
            if isinstance(v, (int, float)):
                known.add(round(float(v), 2))
        check = guardrails.check_output(llm_answer, evidence=res.get("evidence") or "", question=question,
                                        llm_generated=True, known_figures=known)
        if not check.reject_llm_answer:
            return llm_answer
        res["guardrail_fallback"] = check.flags
        if res.get("evidence"):
            return _format_evidence_as_answer(res, student_context=student_context)
        return guardrails.PROMPT_LEAK_RESPONSE

    def _guardrail_reply(self, verdict, effective_uid: str, is_authenticated: bool) -> Dict[str, Any]:
        """Envelope for a refused/redirected query, same shape as a normal answer."""
        category = verdict.category or "blocked"
        if is_authenticated and category == "crisis":
            # Keep the (redacted) exchange so the student's history is coherent; other refusals are not stored.
            try:
                self.chat_repo.add_message(user_id=effective_uid, role="user", content=verdict.sanitized_query)
                self.chat_repo.add_message(user_id=effective_uid, role="assistant", content=verdict.response,
                                           status="guardrail_crisis", matched_college=None, evidence="")
            except Exception as e:  # pragma: no cover
                logger.warning("Could not persist crisis exchange: %s", e)
        metrics.inc("neev_chat_requests_total", {"status": f"guardrail_{category}", "intent": "guardrail",
                                                 "authenticated": str(is_authenticated).lower()})
        follow_ups = ["Suggest colleges for my percentile", "Explain the CAP round process",
                      "Which documents do I need for CAP?"]
        structured = {
            "format_version": "2.0", "intent": "guardrail", "status": f"guardrail_{category}",
            "title": "Neev AI Guidance", "summary": verdict.response.splitlines()[0],
            "profile_applied": {}, "tier_summary": None,
            "sections": [{"heading": "Overview", "items": [l.lstrip("-• ").strip() for l in verdict.response.splitlines() if l.strip()]}],
            "citations": [], "disclaimer": "", "follow_ups": [] if category == "crisis" else follow_ups,
            "guardrails": {"input": category, "input_pii_redacted": verdict.pii_types},
        }
        return {
            "profile_note": None, "success": True, "status": f"guardrail_{category}", "intent": "guardrail",
            "query_type": "guardrail", "matched_college": None, "total_matches": 0, "candidates": [],
            "message": verdict.response, "structured_answer": structured, "raw_evidence": "",
            "offer_pdf": False, "pdf_url": None, "shortlist": [], "student_context_applied": False,
            "personalized_for": None,
        }

    def get_shortlist_pdf(self, report_id: str) -> Optional[bytes]:
        """Render the PDF for a report id issued by ``answer_query`` (unguessable, TTL-bound)."""
        if not report_id or len(report_id) < 16:
            return None
        entry = self.cache.get(f"report:{report_id}")
        if not entry or not entry.get("shortlist"):
            return None
        try:
            from scripts.pdf_generator import generate_college_list_pdf
            return generate_college_list_pdf(
                query_title=entry.get("query", "College Shortlist Report"),
                colleges=entry["shortlist"],
                user_context=entry.get("user_context"),
            )
        except Exception:
            logger.exception("PDF generation failed")
            return None

    def get_user_history(self, user_id: str, authenticated_uid: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        """History for ``user_id``. Callers must be that user (enforced here and at the route)."""
        if user_id == GUEST_ID or not authenticated_uid:
            return {"success": True, "user_id": user_id, "total_messages": 0, "history": []}
        if user_id != authenticated_uid:
            from neev_backend.core.exceptions import AuthorizationError
            raise AuthorizationError("Access denied. You cannot view another student's conversation history.")

        history = self.chat_repo.get_history(user_id=user_id, limit=max(1, min(int(limit), 200)))
        return {
            "success": True,
            "user_id": user_id,
            "total_messages": len(history),
            "history": history,
        }
