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

from admiro_backend.config.settings import settings
from admiro_backend.core import metrics
from admiro_backend.core.interfaces.repository_interface import IChatRepository, IProfileRepository, IUserRepository
from admiro_backend.core.interfaces.auth_interface import ITokenProvider
from admiro_backend.core.interfaces.chat_interface import IContextBuilder
from admiro_backend.services.chat import guardrails, i18n, i18n_answers

logger = logging.getLogger("admiro.chat")
GUEST_ID = "guest"

# Bounded pool so a slow/hung pipeline cannot exhaust the server's request threads.
_CHAT_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="chat")


_FOLLOW_UP_RE = re.compile(r"\b(it|its|this|that|these|those|they|them|their|same|also|above|previous|"
                           r"there|here|again|more|else|instead|what about|how about|and for)\b", re.I)


def _is_self_contained(query: str) -> bool:
    """Only cache questions that do not lean on the previous turn ("what about its fees?")."""
    words = re.findall(r"\w+", query or "")
    return len(words) >= 4 and not _FOLLOW_UP_RE.search(query or "")


MAX_FACT_ROWS = 8  # a short, readable answer; the rest is one tap away (trend / college page)


def _format_evidence_as_answer(
    res: Dict[str, Any],
    student_context: Optional[Dict[str, Any]] = None,
    language: str = "en",
) -> str:
    """Convert raw evidence text into a clean, readable structured Markdown answer.

    ``language`` (mr | hi) renders every fixed line in that language and each evidence row through
    ``i18n.localize_evidence_line``; rows that match no known template (quoted source text) stay as-is.
    The evidence itself (LLM prompt, ``raw_evidence``) is never changed.
    """
    lang = i18n.normalize_language(language)

    def tr(key: str, **kw) -> str:
        return i18n.t(key, lang, **kw)

    matched = i18n.localize_label(res.get("matched_college"), lang) or tr("ev_institute_record")
    code = res.get("institute_code")
    raw_ev = (res.get("evidence") or "").strip()

    header = f"### {matched}" + (tr("code_paren", code=code) if code else "")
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
                    meta_parts.append(tr("ev_fra_fee", fee=f"{ann_fee:,.0f}"))
                if med_pkg:
                    meta_parts.append(tr("ev_median_ctc", pkg=f"{med_pkg/100000:.2f}"))
                if naac:
                    meta_parts.append(tr("ev_naac", grade=naac))
                if meta_parts:
                    lines.append(" | ".join(meta_parts))
                    lines.append("")
        except Exception:
            pass

    citations: List[str] = []

    rows: List[str] = []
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
        else:
            body = line
        # The personalised note repeats "Your Applied Profile" below; keep the answer free of duplicates.
        if body.startswith(("Candidate Category:", "Recommendation: Review this institute")):
            continue
        rows.append(body)

    # The student's own category and the newest year first; every cutoff row as one short plain line.
    student_cat = (student_context or {}).get("category")
    rows.sort(key=lambda b: i18n_answers.cutoff_row_rank(b, student_cat))
    # Cutoff rows of one branch + category are grouped under that label so it is not repeated on every line.
    groups: List[tuple] = []  # (label or None, [lines])
    shown = 0
    for body in rows:
        if shown >= MAX_FACT_ROWS:
            break
        split = i18n_answers.split_cutoff_row(body, lang)
        if split:
            label, line = split
        else:
            label = None
            line = body if lang == "en" else (i18n.localize_evidence_line(body, lang) or body)
        if groups and groups[-1][0] == label:
            groups[-1][1].append(line)
        else:
            match = next((g for g in groups if g[0] == label), None)
            if match:
                match[1].append(line)
            else:
                groups.append((label, [line]))
        shown += 1

    for label, items in groups:
        lines.append(f"#### {label}" if label else f"**{tr('ev_facts')}**")
        lines.extend(f"- {it}" for it in items)
        lines.append("")
    if len(rows) > MAX_FACT_ROWS and lines:
        lines.insert(len(lines) - 1, tr("ev_more", n=len(rows) - MAX_FACT_ROWS))

    if student_context:
        pct = student_context.get("percentile") or student_context.get("percentage")
        cat = student_context.get("category")
        if pct or cat:
            lines.append(f"**{tr('ev_profile')}**")
            parts = []
            if pct is not None:
                parts.append(tr("ev_score", pct=f"{float(pct):.2f}"))
            if cat:
                parts.append(tr("ev_category", cat=cat))
            lines.append(f"- {' | '.join(parts)}")
            lines.append("")

    if citations:
        lines.append(f"**{tr('ev_sources')}**")
        lines.append(tr("ev_ids", ids="`, `".join(citations[:5])))
        lines.append("")

    lines.append(tr("ev_footer"))
    return "\n".join(lines)


_EVIDENCE_ID = re.compile(r"\s*`?\[?\d{4}-\d{2}:[^\s`\]]+\]?`?")
_ITALIC_NOTE = re.compile(r"^\*[^*].*[^*]\*$")


def _plain(text: str) -> str:
    """Display text without Markdown markers or raw evidence IDs (those stay in `citations`)."""
    t = _EVIDENCE_ID.sub("", text or "")
    t = re.sub(r"\*\*([^*]+)\*\*", r"\1", t)
    return re.sub(r"\s{2,}", " ", t).strip(" |·")


def _tidy_sections(sections: List[Dict[str, Any]], lang: str) -> List[Dict[str, Any]]:
    """Keep answer sections short and clear for students.

    Drops the evidence-ID list (it is in `citations`) and italic footnotes (they duplicate the
    disclaimer), removes raw evidence IDs and Markdown markers from lines, and drops empty sections.
    """
    sources_heading = i18n.t("ev_sources", lang)
    out = []
    for sec in sections:
        if sec.get("heading") == sources_heading:
            continue
        items = []
        for it in sec.get("items") or []:
            if _ITALIC_NOTE.match(it.strip()):
                continue
            clean = _plain(it)
            if clean and clean not in items:
                items.append(clean)
        if items:
            out.append({**sec, "items": items})
    return out


def _cutoff_headline(r: Dict[str, Any], pct: Any, cat: Any, lang: str) -> Optional[str]:
    """'Latest GOPENS cutoff: 99.90 percentile (2025-26, Round 1). Your 93.00 is below it, …' or None."""
    rows = []
    for raw in (r.get("evidence") or "").splitlines():
        body = re.sub(r"^\[[^\]]+\]\s*", "", raw.strip())
        if i18n_answers._CUTOFF_ROW.match(body):
            rows.append(body)
    if not rows:
        return None
    rows.sort(key=lambda b: i18n_answers.cutoff_row_rank(b, cat))
    g = i18n_answers._CUTOFF_ROW.match(rows[0]).groupdict()
    try:
        cut = float(g["pct"].rstrip("%"))
    except ValueError:
        return None
    line = i18n.t("cut_headline", lang, cat=g["cat"], pct=f"{cut:.2f}", year=g["year"], rnd=g["rnd"])
    try:
        mine = float(pct)
    except (TypeError, ValueError):
        return line
    key = "cut_above" if mine >= cut + 1 else "cut_near" if mine >= cut - 1 else "cut_below"
    return f"{line} {i18n.t(key, lang, mine=f'{mine:.2f}')}"


def _build_structured_answer(
    res: Optional[Dict[str, Any]],
    display_text: str,
    query: str,
    student_context: Optional[Dict[str, Any]] = None,
    language: str = "en",
) -> Dict[str, Any]:
    """Produce a consistent structured answer envelope for both Web and Expo Mobile UIs.

    Fixed strings (title, summary, headings, follow-ups, disclaimer) follow ``language``; college
    names, institute codes and DTE choice codes stay exactly as in the official records.
    """
    lang = i18n.normalize_language(language)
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
        matched = r.get("matched_college")
        # The orchestrator's generic "Multiple Colleges (N institutes in X)" label is English UI copy:
        # localise it. A real institute name is kept as-is (names are never translated).
        if matched and lang != "en" and str(matched).startswith("Multiple Colleges"):
            matched = None
        matched = i18n.localize_label(matched, lang)
        title = matched or i18n.t("shortlist_title", lang, n=len(shortlist))
        summary = i18n.t(
            "shortlist_summary", lang, n=len(shortlist),
            loc=i18n.t("in_loc", lang, loc=i18n.term(loc, lang)) if loc else "",
            pct=i18n.t("for_pct", lang, pct=f"{float(pct):.2f}") if pct is not None else "",
            cat=f" ({cat})" if cat else "",
            reach=tier_summary["reach"], target=tier_summary["target"], safety=tier_summary["safety"],
        )
    elif r.get("matched_college"):
        title = i18n.localize_label(r["matched_college"], lang)
        # A direct answer first: the cutoff in the student's category and what it means for them.
        headline = _cutoff_headline(r, pct, cat, lang) if intent in ("cutoff", "both") else None
        summary = headline or (display_text.splitlines()[0].lstrip("# ").strip() if display_text else title)
    else:
        first = display_text.splitlines()[0].lstrip("# ").strip() if display_text else ""
        if r.get("intent") == "admission_guidance" and first:
            # The topic becomes the title (instead of a generic one) and is not repeated as the summary.
            title, summary = _plain(first), i18n.t("guidance_summary", lang)
        else:
            title = i18n.t("guidance_title", lang)
            summary = first or i18n.t("response_ready", lang)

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
                sections.append({"heading": i18n.heading(current_heading, lang), "items": current_items})
                current_items = []
            current_heading = line.lstrip("# ").strip()
            continue
        if line.startswith("**") and line.endswith("**") and len(line) < 60:
            if current_items:
                sections.append({"heading": i18n.heading(current_heading, lang), "items": current_items})
                current_items = []
            current_heading = line.strip("* ").strip()
            continue
        cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
        cleaned = cleaned.lstrip("-• ").strip()
        if cleaned:
            current_items.append(cleaned)

    if current_items:
        sections.append({"heading": i18n.heading(current_heading, lang), "items": current_items})

    # Follow-up prompts tailored to response type
    if shortlist:
        follow_ups = i18n.follow_ups("shortlist", lang)[:3] + i18n.follow_ups("shortlist_tools", lang)
    elif status_val == "needs_clarification":
        follow_ups = i18n.follow_ups("clarify", lang)
    else:
        follow_ups = i18n.follow_ups("default", lang)

    citations = r.get("citations") or i18n.default_citations(lang)
    warnings = r.get("warnings") or [i18n.t("disclaimer", lang)]
    disclaimer = warnings[0] if lang == "en" or r.get("warnings") is None else i18n.t("disclaimer", lang)

    tidy = _tidy_sections(sections, lang)
    clean_title = _plain(title)
    for sec in tidy:
        # "### PICT (Code: 06271)" repeats the title as a heading: call it "Key facts" instead.
        heading = _plain(sec["heading"])
        if clean_title and heading != clean_title and heading.startswith(clean_title):
            sec["heading"] = i18n.t("key_facts", lang)
            if _plain(summary).startswith(clean_title) and sec["items"]:
                summary = sec["items"][0]
    return {
        "format_version": "2.0",
        "language": lang,
        "intent": intent,
        "status": status_val,
        "title": _plain(title),
        "summary": _plain(summary),
        "profile_applied": profile_applied,
        "tier_summary": tier_summary if shortlist else None,
        "sections": tidy[:8],
        "citations": citations,
        "disclaimer": disclaimer,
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
        document_service=None,
    ):
        self.chat_repo = chat_repo
        self.profile_repo = profile_repo
        self.user_repo = user_repo
        self.token_provider = token_provider
        self.context_builder = context_builder
        self._orchestrator = orchestrator
        self._cache = cache
        self.document_service = document_service
        self._orchestrator_lock = threading.Lock()
        self._init_lock = threading.Lock()
        self.tools = None

    def attach_tools(self, admission_service, subscription_service) -> None:
        """Let chat run the CAP simulator, 4-year cost and allotment advice (same code as the Tools pages)."""
        from admiro_backend.services.chat.tools import ChatTools
        self.tools = ChatTools(lambda: admission_service, lambda: subscription_service, lambda: self.cache,
                               lambda: getattr(self.orchestrator, "entity_resolver", None))

    @property
    def cache(self):
        if self._cache is None:
            try:
                from scripts.cache_service import get_cache_service
            except ImportError:  # pragma: no cover
                from cache_service import get_cache_service  # type: ignore[import-not-found]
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

    def _run_orchestrator(
        self,
        query: str,
        student_context,
        session_id: str,
        user_id: str,
        feasibility_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        timeout = settings.CHAT_TIMEOUT_SECONDS

        def _call():
            if not self._orchestrator_lock.acquire(timeout=timeout):
                raise TimeoutError("Chat engine is busy.")
            try:
                return self.orchestrator.answer(query, student_context=student_context,
                                                session_id=session_id, user_id=user_id,
                                                feasibility_filter=feasibility_filter)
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
        language: str = "en",
        uploaded_doc_id: Optional[str] = None,
        feasibility_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Answer a chat query.

        ``language`` (en | mr | hi) localises the structured answer and, when an LLM is available,
        the answer text. ``uploaded_doc_id`` grounds the answer on a PDF the caller uploaded: its
        facts (e.g. scorecard percentile/category) override the stored profile for this answer and
        its matching lines are cited as ``[Uploaded PDF: <file>, p.<N>]``.

        Identity comes ONLY from a verified token; a client-supplied ``user_id``
        is never trusted. Unauthenticated callers are guests: no profile is
        loaded, nothing is persisted, and conversation memory is keyed by an
        anonymous ``session_id`` (or is stateless when none is sent).
        """
        claims = claims or self._resolve_identity(raw_token)
        is_authenticated = bool(claims)
        effective_uid = claims["sub"] if claims else GUEST_ID

        # Input guardrails run before anything is logged, persisted, or sent to the LLM.
        lang = i18n.normalize_language(language)
        verdict = guardrails.check_input(query, max_chars=settings.CHAT_MAX_QUERY_CHARS, language=lang)
        clean_query = verdict.sanitized_query  # PII-redacted, normalised
        if not clean_query:
            from admiro_backend.core.exceptions import ValidationError
            raise ValidationError("Empty query provided.")
        if not verdict.allowed:
            return self._guardrail_reply(verdict, effective_uid, is_authenticated, lang)

        # Marathi / Hindi / Hinglish vocabulary -> English keywords for the CAP pipeline.
        pipeline_query = i18n.normalize_query(clean_query)

        pdf = None
        if uploaded_doc_id:
            if not (is_authenticated and self.document_service):
                from admiro_backend.core.exceptions import AuthenticationError
                raise AuthenticationError("Log in to ask questions about an uploaded PDF.")
            doc = self.document_service.get_for_user(uploaded_doc_id, effective_uid)
            pdf = self.document_service.grounding(doc, f"{clean_query} {pipeline_query}")

        memory_sid = effective_uid if is_authenticated else (
            f"anon:{session_id}" if session_id else f"anon:{uuid.uuid4().hex}"
        )
        student_context = None

        profile_note = ""
        if is_authenticated:
            try:
                from admiro_backend.services.profile.profile_service import (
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

        pdf_profile_applied = False
        if pdf:
            # The uploaded PDF is the most specific source for this answer: its scorecard facts win.
            facts = pdf["facts"]
            student_context = dict(student_context or {"user_id": effective_uid})
            if facts.get("percentile") is not None:
                student_context["percentile"] = student_context["percentage"] = float(facts["percentile"])
                pdf_profile_applied = True
            if facts.get("category"):
                student_context["category"] = facts["category"]
                pdf_profile_applied = True
            student_context["uploaded_document_evidence"] = pdf["evidence"]
        if lang != "en":
            student_context = dict(student_context or {"user_id": effective_uid})
            student_context["response_language"] = lang

        if self.tools is not None and not pdf:
            try:
                tool_res = self.tools.answer(clean_query, pipeline_query, lang, effective_uid, is_authenticated, memory_sid)
            except Exception:
                tool_res = None
                logger.exception("Chat tool failed; answering normally")
            if tool_res:
                return self._tool_reply(tool_res, effective_uid, is_authenticated, lang, profile_note, student_context)

        cache_key = None
        if (is_authenticated and not pdf and not profile_note and settings.CHAT_CACHE_TTL_SECONDS > 0
                and _is_self_contained(pipeline_query)):
            cache_key = self._answer_cache_key(effective_uid, lang, clean_query, student_context, feasibility_filter)
            hit = self.cache.get(cache_key) if cache_key else None
            if isinstance(hit, dict) and hit.get("structured_answer"):
                self.chat_repo.add_message(user_id=effective_uid, role="assistant", content=hit.get("message") or "",
                                           status=hit.get("status") or "answered",
                                           matched_college=hit.get("matched_college"),
                                           evidence=hit.get("raw_evidence") or "")
                metrics.inc("admiro_chat_requests_total", {"status": "cache_hit", "intent": hit.get("intent") or "info",
                                                         "authenticated": "true"})
                return {**hit, "cached": True, "elapsed_ms": 0}

        res: Optional[Dict[str, Any]] = None
        status_val = "answered"
        matched_college = None
        evidence = ""
        display_text = i18n.t("chat_ready", lang)
        total_matches = 0
        candidates = []
        intent = "info"
        query_type = "single_college"
        started = time.perf_counter()

        if self.orchestrator:
            try:
                res = self._run_orchestrator(pipeline_query, student_context, memory_sid, effective_uid, feasibility_filter=feasibility_filter)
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
                    display_text = message + "\n\n" + _format_evidence_as_answer(res, student_context=student_context,
                                                                                language=lang)
                elif message and not llm_answer:
                    display_text = message
                elif llm_answer and res.get("answer_source") == "llm":
                    display_text = self._guard_llm_answer(llm_answer, res, clean_query, student_context, lang)
                elif llm_answer:
                    display_text = llm_answer
                elif evidence:
                    display_text = _format_evidence_as_answer(res, student_context=student_context, language=lang)
                else:
                    display_text = i18n.t("chat_no_records", lang)
            except (FuturesTimeout, TimeoutError):
                res = None
                status_val = "timeout"
                display_text = i18n.t("chat_timeout", lang)
                logger.error("Chat pipeline timed out after %ss", settings.CHAT_TIMEOUT_SECONDS)
            except Exception:
                res = None
                status_val = "error"
                display_text = i18n.t("chat_error", lang)
                logger.exception("Chat pipeline failed")
        else:
            status_val = "unavailable"

        duration = time.perf_counter() - started
        metrics.inc("admiro_chat_requests_total", {"status": status_val, "intent": intent,
                                                 "authenticated": str(is_authenticated).lower()})
        metrics.observe("admiro_chat_duration_seconds", duration, {"intent": intent})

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

        if pdf:
            display_text, status_val = self._compose_pdf_answer(pdf, res, display_text, status_val, lang,
                                                                pdf_profile_applied)
            evidence = f"{evidence}\n{pdf['evidence']}".strip()

        out = guardrails.check_output(display_text, evidence=evidence, question=clean_query, language=lang)
        display_text = out.text
        if verdict.notices:
            display_text = "\n\n".join([*verdict.notices, display_text])

        structured_answer = _build_structured_answer(res, display_text, clean_query, student_context=student_context,
                                                     language=lang)
        if pdf:
            pdf_cites = [f"Uploaded PDF: {pdf['filename']}" + (
                f" (p.{', p.'.join(str(n) for n in pdf['pages_cited'])})" if pdf["pages_cited"] else "")]
            structured_answer["citations"] = pdf_cites + list(structured_answer.get("citations") or [])
            structured_answer["document"] = {"doc_id": pdf["doc_id"], "filename": pdf["filename"],
                                             "doc_type": pdf["doc_type"], "pages_cited": pdf["pages_cited"]}
            structured_answer["grounded_on_pdf"] = True
            if not shortlist_data:
                structured_answer["title"] = i18n.t("pdf_title", lang)
                structured_answer["follow_ups"] = i18n.follow_ups("pdf", lang)
        # Everything the pipeline generates is localised; the note is only shown when quoted source text
        # (college-profile passages, lines from an uploaded PDF, free-text data) is still in English.
        if (lang != "en" and not (isinstance(res, dict) and res.get("answer_source") == "llm")
                and i18n.needs_translation_note(structured_answer.get("sections"))):
            structured_answer["translation_note"] = i18n.t("translation_note", lang)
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
        result = {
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
            "language": lang,
            "uploaded_doc_id": pdf["doc_id"] if pdf else None,
            "cached": False,
            "elapsed_ms": round(duration * 1000),
        }
        if cache_key and status_val in ("answered", "evidence_only"):
            try:
                self.cache.set(cache_key, result, ttl_seconds=settings.CHAT_CACHE_TTL_SECONDS)
            except Exception as e:  # cache is an optimisation only
                logger.debug("answer cache set failed: %s", e)
        return result

    def _tool_reply(self, tool_res: Dict[str, Any], uid: str, is_authenticated: bool, lang: str,
                    profile_note: str, student_context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        message = tool_res["message"]
        if is_authenticated:
            self.chat_repo.add_message(user_id=uid, role="assistant", content=message, status="answered",
                                       matched_college=None, evidence=tool_res.get("evidence") or "")
        metrics.inc("admiro_chat_requests_total", {"status": "answered", "intent": tool_res["intent"],
                                                 "authenticated": str(is_authenticated).lower()})
        if profile_note:
            message = f"{profile_note}\n\n{message}"
        return {
            "profile_note": profile_note or None, "success": True, "status": "answered",
            "intent": tool_res["intent"], "query_type": "tool", "matched_college": None, "total_matches": 0,
            "candidates": [], "message": message, "structured_answer": tool_res["structured_answer"],
            "raw_evidence": tool_res.get("evidence") or "", "offer_pdf": False, "pdf_url": None, "shortlist": [],
            "student_context_applied": bool(student_context),
            "personalized_for": student_context.get("name") if student_context else None,
            "language": lang, "uploaded_doc_id": None, "cached": False, "elapsed_ms": 0,
        }

    @staticmethod
    def _answer_cache_key(user_id: str, lang: str, query: str, student_context: Optional[Dict[str, Any]],
                          feasibility_filter: Optional[str] = None) -> str:
        """Same user + same question (case/space-insensitive) + same language + same profile + same
        Match/Safe filter => same answer."""
        import hashlib
        import json as _json
        norm = re.sub(r"\s+", " ", (query or "").strip().lower())
        ctx = _json.dumps(student_context or {}, sort_keys=True, default=str)
        tier = f"|tier={feasibility_filter}" if feasibility_filter and feasibility_filter != "all" else ""
        digest = hashlib.sha256(f"{lang}|{norm}|{ctx}{tier}".encode("utf-8")).hexdigest()[:32]
        return f"chat_answer:{user_id}:{digest}"

    def warm_up(self) -> Dict[str, Any]:
        """Build the pipeline and run representative queries so data, models and indexes are loaded.

        Called in a background thread at startup (WARM_ON_STARTUP). Nothing is persisted.
        """
        started = time.perf_counter()
        steps: Dict[str, Any] = {}
        try:
            orch = self.orchestrator
            steps["pipeline_ms"] = round((time.perf_counter() - started) * 1000)
            if orch is not None:
                for q in ("Suggest colleges for Computer Engineering at 92 percentile in Pune",
                          "What is COEP cutoff for Computer Engineering"):
                    t = time.perf_counter()
                    try:
                        self._run_orchestrator(q, {"user_id": "warmup", "percentile": 92.0, "category": "OPEN"},
                                               "warmup", "warmup")
                    except Exception as e:  # warm-up must never crash startup
                        logger.warning("warm-up query failed: %s", type(e).__name__)
                    steps.setdefault("queries_ms", []).append(round((time.perf_counter() - t) * 1000))
        except Exception as e:
            logger.warning("warm-up failed: %s", e)
        steps["total_ms"] = round((time.perf_counter() - started) * 1000)
        logger.info("chat warm-up finished", extra={"warmup": steps})
        return steps

    # -------------------------------------------------------- PDF grounding
    @staticmethod
    def _compose_pdf_answer(pdf: Dict[str, Any], res: Optional[Dict[str, Any]], cap_text: str, status_val: str,
                            lang: str, profile_applied: bool):
        """PDF facts and matching lines first (each cited by page), then verified CAP records if relevant.

        When an LLM already wrote the answer from the combined evidence (it cites [Uploaded PDF: …]),
        that answer is kept and only the facts block is added.
        """
        cite = pdf["cite"]
        name = pdf["filename"]
        lines: List[str] = [f"### {i18n.t('pdf_heading', lang, name=name)}"]
        if pdf.get("summary"):
            lines.append(f"- {i18n.localize_pdf_summary(pdf['summary'], lang)}")
        facts, fact_pages = pdf["facts"], pdf["fact_pages"]
        fact_rows = []
        for key in ("exam", "percentile", "category", "merit_number"):
            if facts.get(key) is not None:
                fact_rows.append(f"- {i18n.t('fact_' + key, lang)}: {facts[key]} {cite(fact_pages.get(key))}")
        for key in ("choice_codes", "institute_codes", "fee_amounts"):
            vals = facts.get(key) or []
            if vals:
                shown = ", ".join(vals[:12]) + (" …" if len(vals) > 12 else "")
                fact_rows.append(f"- {i18n.t('fact_' + key, lang)} ({len(vals)}): {shown} {cite(None)}")
        if fact_rows:
            lines += ["", f"**{i18n.t('pdf_facts', lang)}**", *fact_rows]
        if profile_applied:
            lines += ["", f"_{i18n.t('pdf_applied', lang)}_"]

        llm_used_pdf = isinstance(res, dict) and res.get("answer_source") == "llm" and "[Uploaded PDF" in (cap_text or "")
        if not llm_used_pdf:
            if pdf["snippets"]:
                lines += ["", f"**{i18n.t('pdf_lines', lang)}**"]
                lines += [f"- {s['text']} {cite(s['page'])}" for s in pdf["snippets"]]
            elif not fact_rows:
                lines += ["", i18n.t("pdf_none", lang, name=name)]

        cap_useful = isinstance(res, dict) and status_val not in ("needs_clarification", "error", "timeout",
                                                                  "unavailable", "out_of_scope") and bool(cap_text)
        if cap_useful:
            lines += ["", f"### {i18n.t('cap_heading', lang)}", cap_text]
        return "\n".join(lines), (status_val if cap_useful else "answered")

    # ------------------------------------------------------------ guardrails
    def _guard_llm_answer(self, llm_answer: str, res: Dict[str, Any], question: str,
                          student_context: Optional[Dict[str, Any]], lang: str = "en") -> str:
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
            return _format_evidence_as_answer(res, student_context=student_context, language=lang)
        return guardrails.PROMPT_LEAK_RESPONSE

    def _guardrail_reply(self, verdict, effective_uid: str, is_authenticated: bool, lang: str = "en") -> Dict[str, Any]:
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
        metrics.inc("admiro_chat_requests_total", {"status": f"guardrail_{category}", "intent": "guardrail",
                                                 "authenticated": str(is_authenticated).lower()})
        follow_ups = i18n.follow_ups("guardrail", lang)
        structured = {
            "format_version": "2.0", "language": lang, "intent": "guardrail", "status": f"guardrail_{category}",
            "title": i18n.t("guidance_title", lang), "summary": verdict.response.splitlines()[0],
            "profile_applied": {}, "tier_summary": None,
            "sections": [{"heading": i18n.heading("Overview", lang),
                          "items": [l.lstrip("-• ").strip() for l in verdict.response.splitlines() if l.strip()]}],
            "citations": [], "disclaimer": "", "follow_ups": [] if category == "crisis" else follow_ups,
            "guardrails": {"input": category, "input_pii_redacted": verdict.pii_types},
        }
        return {
            "profile_note": None, "success": True, "status": f"guardrail_{category}", "intent": "guardrail",
            "query_type": "guardrail", "matched_college": None, "total_matches": 0, "candidates": [],
            "message": verdict.response, "structured_answer": structured, "raw_evidence": "",
            "offer_pdf": False, "pdf_url": None, "shortlist": [], "student_context_applied": False,
            "personalized_for": None, "language": lang, "uploaded_doc_id": None,
        }

    def profile_report_pdf(self, user_id: str, language: str = "en") -> bytes:
        """College-list PDF built straight from the student's profile (no chat question needed)."""
        from admiro_backend.core.exceptions import ValidationError
        lang = i18n.normalize_language(language)
        profile = self.profile_repo.get_by_user_id(user_id)
        user_rec = self.user_repo.get_by_id(user_id)
        ctx = self.context_builder.build_context(user_id=user_id, profile=profile or {}, user_record=user_rec) or {}
        if not ctx.get("percentile"):
            raise ValidationError("Add your MHT-CET percentile in your profile to create the report.")
        branches = ctx.get("preferred_branches") or ["Computer Engineering"]
        branch = branches[0] if isinstance(branches, list) else str(branches)
        locations = ctx.get("locations") or []
        place = f" in {locations[0]}" if locations else ""
        query = f"Suggest colleges for {branch} at {ctx['percentile']} percentile{place} for {ctx.get('category') or 'OPEN'}"
        res = self._run_orchestrator(query, ctx, f"report:{user_id}", user_id)
        shortlist = (res or {}).get("shortlist") or []
        if not shortlist:
            raise ValidationError("No colleges matched your profile yet. Try adding more branches or locations.")
        if locations:
            ctx["location"] = locations[0]
        from scripts.pdf_generator import generate_college_list_pdf
        title = f"{branch} · {ctx['percentile']} · {ctx.get('category') or 'OPEN'}" + (f" · {locations[0]}" if locations else "")
        return generate_college_list_pdf(query_title=title, colleges=shortlist, user_context=ctx, language=lang)

    def get_shortlist_pdf(self, report_id: str, owner: Optional[str] = None, language: str = "en") -> Optional[bytes]:
        """Render the PDF for a report id issued by ``answer_query`` (unguessable, TTL-bound).

        With ``owner`` set, only the user the report was issued to can download it.
        """
        if not report_id or len(report_id) < 16:
            return None
        entry = self.cache.get(f"report:{report_id}")
        if not entry or not entry.get("shortlist"):
            return None
        if owner is not None and entry.get("owner") != owner:
            return None
        try:
            from scripts.pdf_generator import generate_college_list_pdf
            return generate_college_list_pdf(
                query_title=entry.get("query", "College Shortlist Report"),
                colleges=entry["shortlist"],
                user_context=entry.get("user_context"),
                language=i18n.normalize_language(language),
            )
        except Exception:
            logger.exception("PDF generation failed")
            return None

    def get_user_history(self, user_id: str, authenticated_uid: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        """History for ``user_id``. Callers must be that user (enforced here and at the route)."""
        if user_id == GUEST_ID or not authenticated_uid:
            return {"success": True, "user_id": user_id, "total_messages": 0, "history": []}
        if user_id != authenticated_uid:
            from admiro_backend.core.exceptions import AuthorizationError
            raise AuthorizationError("Access denied. You cannot view another student's conversation history.")

        history = self.chat_repo.get_history(user_id=user_id, limit=max(1, min(int(limit), 200)))
        return {
            "success": True,
            "user_id": user_id,
            "total_messages": len(history),
            "history": history,
        }
