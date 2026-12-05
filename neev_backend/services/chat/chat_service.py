# -*- coding: utf-8 -*-
"""
Chat Domain Service.
Coordinates user queries, student context resolution, agent reasoning,
standardized structured answer formatting, and multi-tenant persistence.
"""

import re
from typing import Dict, Any, Optional, List
from neev_backend.core.interfaces.repository_interface import IChatRepository, IProfileRepository, IUserRepository
from neev_backend.core.interfaces.auth_interface import ITokenProvider
from neev_backend.core.interfaces.chat_interface import IContextBuilder


# Module-level shortlist cache for PDF exports across student sessions
USER_SHORTLIST_CACHE: Dict[str, Dict[str, Any]] = {}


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
    """Manages conversational student interactions with evidence-grounded AI reasoning."""

    def __init__(
        self,
        chat_repo: IChatRepository,
        profile_repo: IProfileRepository,
        user_repo: IUserRepository,
        token_provider: ITokenProvider,
        context_builder: IContextBuilder,
        orchestrator=None
    ):
        self.chat_repo = chat_repo
        self.profile_repo = profile_repo
        self.user_repo = user_repo
        self.token_provider = token_provider
        self.context_builder = context_builder
        self._orchestrator = orchestrator

    @property
    def orchestrator(self):
        if self._orchestrator is None:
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
                    except Exception:
                        pass
                llm_call = None
                try:
                    import urllib.request
                    req = urllib.request.Request("http://localhost:11434/api/tags", method="GET")
                    with urllib.request.urlopen(req, timeout=0.8) as resp:
                        if resp.status == 200:
                            from scripts.rag_pipeline import call_llm
                            llm_call = lambda sys_p, usr_p: call_llm(sys_p, usr_p, model="qwen2.5:7b")
                except Exception:
                    llm_call = None

                self._orchestrator = Orchestrator(cutoff_ag, college_ag, llm_call=llm_call)
            except Exception as e:
                print(f"[Warning] Orchestrator initialization: {e}")
        return self._orchestrator

    def answer_query(
        self,
        query: str,
        user_id: str,
        raw_token: Optional[str] = None
    ) -> Dict[str, Any]:
        clean_query = query.strip()
        effective_uid = user_id or "guest"
        student_context = None

        # Resolve authenticated student context if token is present, else check profile by user_id
        if raw_token:
            try:
                payload = self.token_provider.decode_token(raw_token)
                effective_uid = payload["sub"]
            except Exception:
                pass

        try:
            profile = self.profile_repo.get_by_user_id(effective_uid)
            user_rec = self.user_repo.get_by_id(effective_uid) if raw_token else None
            if profile:
                student_context = self.context_builder.build_context(
                    user_id=effective_uid,
                    profile=profile,
                    user_record=user_rec
                )
        except Exception:
            pass

        # 1. Save user query strictly partitioned by effective_uid
        self.chat_repo.add_message(user_id=effective_uid, role="user", content=clean_query)

        # 2. Process query via Orchestrator
        res: Optional[Dict[str, Any]] = None
        status_val = "answered"
        matched_college = None
        evidence = ""
        display_text = "I am ready to help you analyze college cutoffs, admissions rules, and career streams."
        total_matches = 0
        candidates = []
        intent = "info"
        query_type = "single_college"

        if self.orchestrator:
            try:
                res = self.orchestrator.answer(clean_query, student_context=student_context, session_id=effective_uid, user_id=effective_uid)
                status_val = res.get("status", "answered")
                matched_college = res.get("matched_college")
                evidence = res.get("evidence", "")
                message = res.get("message", "")
                total_matches = res.get("total_matches", 0)
                candidates = res.get("candidates", [])
                intent = res.get("intent", "info")
                query_type = res.get("query_type", "single_college")
                llm_answer = res.get("answer")

                if message and not llm_answer:
                    display_text = message
                elif llm_answer:
                    display_text = llm_answer
                elif evidence:
                    display_text = _format_evidence_as_answer(res, student_context=student_context)
                else:
                    display_text = "I could not locate specific historical records matching those exact parameters. Please try refining your college name, category, or branch."
            except Exception as e:
                status_val = "error"
                display_text = f"An issue occurred while processing your request: {str(e)}"

        offer_pdf = False
        shortlist_data = []
        if isinstance(res, dict):
            offer_pdf = bool(res.get("offer_pdf", False))
            shortlist_data = res.get("shortlist", [])

        if offer_pdf or shortlist_data:
            USER_SHORTLIST_CACHE[effective_uid] = {
                "shortlist": shortlist_data,
                "query": clean_query,
                "user_context": student_context or {"user_id": effective_uid}
            }

        structured_answer = _build_structured_answer(res, display_text, clean_query, student_context=student_context)

        # 3. Save assistant response strictly partitioned by effective_uid
        self.chat_repo.add_message(
            user_id=effective_uid,
            role="assistant",
            content=display_text,
            status=status_val,
            matched_college=matched_college,
            evidence=evidence
        )

        return {
            "success": True,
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
            "pdf_url": f"/api/chat/pdf/{effective_uid}" if offer_pdf else None,
            "shortlist": shortlist_data,
            "student_context_applied": bool(student_context),
            "personalized_for": student_context.get("name") if student_context else None
        }

    def get_shortlist_pdf(self, user_id: str) -> Optional[bytes]:
        entry = USER_SHORTLIST_CACHE.get(user_id)
        if not entry or not entry.get("shortlist"):
            if self.orchestrator and getattr(self.orchestrator, "_conv_context", {}).get("last_shortlist"):
                entry = {
                    "shortlist": self.orchestrator._conv_context["last_shortlist"],
                    "query": "College Shortlist Report",
                    "user_context": {
                        "location": self.orchestrator._conv_context.get("location"),
                        "category": self.orchestrator._conv_context.get("category"),
                        "percentile": self.orchestrator._conv_context.get("percentile"),
                        "preferred_branches": self.orchestrator._conv_context.get("preferred_branches"),
                    }
                }
            else:
                return None
        try:
            from scripts.pdf_generator import generate_college_list_pdf
            return generate_college_list_pdf(
                query_title=entry.get("query", "College Shortlist Report"),
                colleges=entry["shortlist"],
                user_context=entry.get("user_context")
            )
        except Exception as e:
            print(f"[PDF Generation Error] {e}")
            return None

    def get_user_history(self, user_id: str, authenticated_uid: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        if authenticated_uid and user_id != authenticated_uid:
            from neev_backend.core.exceptions import AuthorizationError
            raise AuthorizationError("Access denied. You cannot view another student's conversation history.")

        history = self.chat_repo.get_history(user_id=user_id, limit=limit)
        return {
            "success": True,
            "user_id": user_id,
            "total_messages": len(history),
            "history": history
        }
