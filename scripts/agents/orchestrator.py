"""
Orchestrator: routes admission and college questions to the appropriate agent.
- Resolves which college the user means using CollegeResolver.
- Classifies question intent (cutoff, info, or both).
- Queries CutoffAgent (structured lookup) or CollegeInfoAgent (vector search).
- If cutoff data is unavailable in the workspace, explicitly reports status='unavailable'
- In Phase 1, ran in evidence-only mode (no LLM call attached).
- In Phase 2, connects local LLM (Ollama / qwen2.5:7b) with grounded anti-hallucination prompting.
"""
from __future__ import annotations

import logging
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

_log = logging.getLogger("admiro.orchestrator")

def _guardrails():
    """Lazy import: importing ``admiro_backend`` pulls in the app container, which needs ``scripts/`` on sys.path.

    Keeping this out of module import time lets the orchestrator be imported standalone (tests, CLI tools).
    """
    root = Path(__file__).resolve().parents[2]
    for p in (str(root), str(root / "scripts")):
        if p not in sys.path:
            sys.path.append(p)
    from admiro_backend.services.chat import guardrails
    return guardrails


def _i18n():
    """Lazy import of the chat localisation tables (same sys.path handling as ``_guardrails``)."""
    root = Path(__file__).resolve().parents[2]
    for p in (str(root), str(root / "scripts")):
        if p not in sys.path:
            sys.path.append(p)
    from admiro_backend.services.chat import i18n
    return i18n

# Support direct and relative imports
try:
    from college_resolver import CollegeResolution, CollegeResolver
except ImportError:
    from scripts.agents.college_resolver import CollegeResolution, CollegeResolver

try:
    from query_intelligence import QueryIntelligenceParser
except ImportError:
    try:
        from scripts.query_intelligence import QueryIntelligenceParser
    except ImportError:
        QueryIntelligenceParser = None

try:
    from conversation_memory import ConversationMemoryStore, ShortlistRecord
except ImportError:
    try:
        from scripts.conversation_memory import ConversationMemoryStore, ShortlistRecord
    except ImportError:
        ConversationMemoryStore = None
        ShortlistRecord = None

try:
    from college_discovery import StructuredCollegeDiscoveryService
    from branch_taxonomy import BranchTaxonomyService
except ImportError:
    try:
        from scripts.college_discovery import StructuredCollegeDiscoveryService
        from scripts.branch_taxonomy import BranchTaxonomyService
    except ImportError:
        StructuredCollegeDiscoveryService = None
        BranchTaxonomyService = None

try:
    from popularity_service import PopularityRankingService
except ImportError:
    try:
        from scripts.popularity_service import PopularityRankingService
    except ImportError:
        PopularityRankingService = None

try:
    from roi_service import ROIService
except ImportError:
    try:
        from scripts.roi_service import ROIService
    except ImportError:
        ROIService = None

try:
    from ml_inference_service import MLInferenceService
except ImportError:
    try:
        from scripts.ml_inference_service import MLInferenceService
    except ImportError:
        MLInferenceService = None

try:
    from admission_rules import AdmissionRulesEngine, EligibilityResult, StudentProfile
    from cutoff_analyzer import CutoffAnalyzer
    from option_planner import OptionFormPlanner
    from recommendation_engine import RecommendationEngine
except ImportError:
    try:
        from scripts.admission_rules import AdmissionRulesEngine, EligibilityResult, StudentProfile
        from scripts.cutoff_analyzer import CutoffAnalyzer
        from scripts.option_planner import OptionFormPlanner
        from scripts.recommendation_engine import RecommendationEngine
    except ImportError:
        AdmissionRulesEngine = None
        EligibilityResult = None
        StudentProfile = None
        CutoffAnalyzer = None
        OptionFormPlanner = None
        RecommendationEngine = None


CUTOFF_KEYWORDS = [
    "cutoff", "percentile", "rank", "closing rank", "merit", "round",
    "gopens", "gscs", "gsts", "lopens", "tfws", "ews", "category", "seat type"
]
TREND_KEYWORDS = [
    "trend", "year-over-year", "previous year", "past years", "cutoffs change",
    "progression", "compare years", "across years", "historical trend"
]
OPTION_PLAN_KEYWORDS = [
    "option form", "preference list", "option plan", "which options", "chances", "attainable", "reach"
]
INFO_KEYWORDS = [
    "placement", "package", "naac", "nirf", "fee", "fees", "hostel",
    "established", "affiliat", "contact", "address", "about", "accreditation",
    "district", "city", "website", "ownership", "type", "university"
]

CUTOFF_UNAVAILABLE = (
    "Cutoff data is not available in this workspace. College-information "
    "retrieval does not include admission cutoffs or CAP round closing figures. "
    "No cutoff values were generated."
)

GENERIC_BRANCH_STOPWORDS: Set[str] = {
    "engineering", "technology", "course", "branch", "department", "degree",
    "bachelor", "btech", "programme", "program", "science", "and", "the", "for",
    "what", "cutoff", "cutoffs", "closing", "rank", "percentile", "score", "round",
    "gopens", "open", "admission", "college", "institute", "government", "govt",
    "trend", "trends", "historical", "previous", "year", "years", "round1", "round2",
    "round3", "cap", "allotment", "seat", "seats", "quota", "give", "tell", "show",
    "please", "status", "avail", "available", "data", "info", "information",
}

LEADING_BRANCH_QUERY_WORDS: Set[str] = {
    "the", "a", "an", "for", "in", "of", "about", "what", "was", "is", "are",
    "tell", "give", "show", "me", "cutoff", "cutoffs", "closing", "merit",
    "rank", "ranks", "percentile", "percentiles", "score", "scores",
    "round", "rounds", "cap", "seat", "seats", "quota", "at", "to", "from",
    "which", "any", "please", "check", "find", "get", "with",
}

COLLEGE_STOPWORDS: Set[str] = {
    "college", "institute", "university", "government", "govt", "school",
    "institution", "academy", "polytechnic", "autonomous",
}

KNOWN_DISCIPLINES: Dict[str, str] = {
    "aerospace": "Aerospace Engineering",
    "aeronautical": "Aeronautical Engineering",
    "biomedical": "Biomedical Engineering",
    "biotechnology": "Biotechnology",
    "chemical": "Chemical Engineering",
    "civil": "Civil Engineering",
    "computer science and engineering": "Computer Science and Engineering",
    "computer science": "Computer Science and Engineering",
    "computer engineering": "Computer Engineering",
    "computer": "Computer Science and Engineering",
    "electrical": "Electrical Engineering",
    "electronics and telecommunication": "Electronics and Telecommunication Engineering",
    "electronics": "Electronics and Telecommunication Engineering",
    "instrumentation": "Instrumentation Engineering",
    "mechanical": "Mechanical Engineering",
    "metallurgical": "Metallurgical Engineering",
    "metallurgy": "Metallurgical Engineering",
    "mining": "Mining Engineering",
    "production": "Production Engineering",
    "textile": "Textile Engineering",
    "mechatronics": "Mechatronics Engineering",
    "robotics": "Robotics and Automation",
    "petroleum": "Petroleum Engineering",
    "automobile": "Automobile Engineering",
    "data science": "Data Science",
    "cyber security": "Cyber Security",
    "cyber": "Cyber Security",
    "information technology": "Information Technology",
    "artificial intelligence": "Artificial Intelligence",
}


# Short forms students type, mapped to words the college's branch name must contain. Checked in order.
# Patterns are case-sensitive where the short form is also an English word ("IT", "CS").
BRANCH_SHORT_FORMS: List[Tuple[str, Tuple[str, ...]]] = [
    (r"(?i)\b(?:entc|e\s*&\s*tc|extc|e\s*and\s*tc|e&t?c)\b|(?i:telecommunication)", ("telecommunication",)),
    (r"(?i:information\s+technology)|\bIT\b", ("information", "technology")),
    (r"(?i)\b(?:aids|ai\s*&\s*ds|ai\s+and\s+ds)\b|(?i:artificial intelligence (?:\(ai\) )?and data science)", ("artificial", "data")),
    (r"(?i)\b(?:aiml|ai\s*&\s*ml)\b|(?i:machine learning)", ("machine", "learning")),
    (r"(?i)data\s+science", ("data", "science")),
    (r"(?i:computer\s+science)|\bCSE?\b", ("computer", "science")),
    (r"(?i)\bcomp\b|computer\s+engineering", ("computer", "engineering")),
    (r"(?i)\bmech\b", ("mechanical",)),
    (r"(?i)\belectrical\b", ("electrical",)),
]
MAX_PREDICTION_GAP = 3.0  # percentile points between a next-year prediction and the latest official cutoff
DISC_DETAIL_PER_TIER = 3  # colleges per Reach/Target/Safety group described in full in a shortlist answer
DISC_HISTORY_ENTRIES = 3  # most recent year/round cutoffs shown per college in a shortlist answer
DISC_TABLE_ROWS = 12  # rows in the shortlist summary table (the cards and the PDF list every college)
# Questions about the student's own chances (matched as whole words: "for me" must not match "for mechanical").
PERSONAL_QUERY_RE = re.compile(
    r"\b(?:my marks|my profile|can i get|for me|suggest|recommend|what can i get|eligible for tfws|tfws)\b")
# Words a short follow-up may contain besides the detail it changes (English, and the Marathi / Hindi
# words left after the query is normalised).
FOLLOW_UP_GLUE = {
    "what", "about", "how", "and", "for", "in", "the", "same", "then", "was", "is", "it", "if", "with", "of",
    "cutoff", "closing", "percentile", "engineering", "engg", "branch", "category", "year", "please", "now", "also",
    "चे", "चा", "ची", "काय", "मध्ये", "आणि", "साठी", "किती", "होता", "होती", "चं",
    "में", "का", "की", "के", "क्या", "कितना", "कितनी", "था", "थी", "और", "लिए", "तो",
}
# Words that name a discipline even when they also appear in a college name ("... Institute of Technology").
DISCIPLINE_WORDS = {"computer", "civil", "mechanical", "electrical", "electronics", "chemical", "information",
                    "instrumentation", "production", "textile", "automobile", "aerospace", "artificial", "data"}


def _format_branch_title(name: str) -> str:
    """Format branch name into title case while keeping standard conjunctions lowercase."""
    minor_words = {"and", "of", "in", "for", "with", "&"}
    words = name.strip().split()
    return " ".join(
        w.lower() if w.lower() in minor_words and i > 0 else w.capitalize()
        for i, w in enumerate(words)
    )


def extract_evidence_identifiers(evidence_text: str) -> List[str]:
    """Extract valid bracketed citation identifiers from evidence text.

    Finds tags like [MHHEI_00001:MHHEI_00001_profile] or [EV-01002-COMP-GOPENS-R1].
    """
    if not evidence_text:
        return []
    matches = re.findall(r"\[([A-Za-z0-9_:\-]+)\]", evidence_text)
    seen = set()
    identifiers: List[str] = []
    for m in matches:
        if m not in seen and not m.lower().startswith("citation") and not m.lower() == "brackets":
            seen.add(m)
            identifiers.append(m)
    return identifiers


def normalize_citations(answer: str, evidence_text: str, intent: Optional[str] = None) -> str:
    """Ensure citation identifiers in the generated answer match exact identifiers from evidence.

    Protects against LLMs substituting literal placeholders (e.g. '[record_id:chunk_id]')
    or fabricating profile citations (e.g. '[MHHEI_00001:MHHEI_00001_profile]') on cutoff facts.
    """
    valid_ids = extract_evidence_identifiers(evidence_text)
    if not valid_ids or not answer:
        return answer

    # Build lookup map for common model mutations
    # E.g. for valid_id 'MHHEI_00001:MHHEI_00001_profile':
    #   'record_id:mhhei_00001_profile' -> 'MHHEI_00001:MHHEI_00001_profile'
    #   'mhhei_00001_profile'           -> 'MHHEI_00001:MHHEI_00001_profile'
    #   'record-id:mhhei_00001_profile' -> 'MHHEI_00001:MHHEI_00001_profile'
    lookup: Dict[str, str] = {}
    for vid in valid_ids:
        lookup[vid.lower()] = vid
        if ":" in vid:
            prefix, chunk = vid.split(":", 1)
            lookup[chunk.lower()] = vid
            lookup[f"record_id:{chunk.lower()}"] = vid
            lookup[f"record-id:{chunk.lower()}"] = vid
            lookup[f"chunk_id:{chunk.lower()}"] = vid

    def _replace_cite(match: re.Match) -> str:
        token = match.group(1).strip()
        token_lower = token.lower()
        if token in valid_ids:
            return f"[{token}]"
        if token_lower in lookup:
            return f"[{lookup[token_lower]}]"
        if token_lower.startswith("record_id:") or token_lower.startswith("record-id:"):
            suffix = token.split(":", 1)[1].strip()
            if suffix.lower() in lookup:
                return f"[{lookup[suffix.lower()]}]"
        # Protect against hallucinated profile citations in cutoff/trend contexts
        if token.startswith("MHHEI_") and (intent in ("cutoff", "trend") or "MHHEI_" not in evidence_text):
            return ""
        return f"[{token}]"

    cleaned = re.sub(r"\[([A-Za-z0-9_:\-]+)\]", _replace_cite, answer)
    cleaned = re.sub(r"  +", " ", cleaned).strip()
    return cleaned



MAX_CUTOFF_ROWS = 40


def _rank_cutoff_records(records: List[Dict[str, Any]], student_category: Optional[str]) -> List[Dict[str, Any]]:
    """Student's category (general seat) first, then other general seats, then special quotas; newest year first."""
    try:
        from admiro_backend.services.chat.i18n_answers import _CAT_CODE, _category_base
    except Exception:  # pragma: no cover - standalone use of the agents package
        return records
    mine = _category_base(student_category)

    def key(r: Dict[str, Any]):
        code = str(r.get("category") or "").upper()
        cm = _CAT_CODE.match(code)
        pre, gl, base = (cm.group("pre"), cm.group("gl"), cm.group("base")) if cm else (None, None, None)
        special = bool(pre) or base in ("ORPHAN", "MI")
        group = (0 if gl == "G" else 1) if (base == mine and not special) else (2 if (not special and gl == "G") else 3 if not special else 4)
        try:
            year = int(str(r.get("academic_year") or "0")[:4])
        except ValueError:
            year = 0
        try:
            rnd = int(r.get("round") or 9)
        except (TypeError, ValueError):
            rnd = 9
        return (group, -year, rnd)

    return sorted(records, key=key)


class Orchestrator:
    def __init__(
        self,
        cutoff_agent: Any = None,
        college_info_agent: Any = None,
        llm_call: Optional[Callable[[str, str], str]] = None,
    ):
        # Data sources are optional during instantiation (e.g. for pure parsing/testing)
        # rag_pipeline.py enforces at least one data source for CLI invocation.
        self.cutoff_agent = cutoff_agent
        self.college_info_agent = college_info_agent
        self.llm_call = llm_call

        self.resolver = CollegeResolver()

        # Populate name index for resolution
        if cutoff_agent is not None and hasattr(cutoff_agent, "_by_code"):
            for code, years in cutoff_agent._by_code.items():
                for college in years.values():
                    self.resolver.register(
                        college.get("institute_name"),
                        institute_code=code or college.get("institute_code"),
                        record_id=college.get("record_id"),
                    )

        if college_info_agent is not None and hasattr(college_info_agent, "list_name_index"):
            for name, entry in college_info_agent.list_name_index().items():
                self.resolver.register(
                    name,
                    institute_code=entry.get("institute_code"),
                    record_id=entry.get("record_id"),
                )

        # Layered entity resolution (code -> exact -> alias -> fuzzy); canonical identity is the institute code.
        self.entity_resolver = None
        try:
            from scripts.agents.entity_resolution import EntityResolver
        except Exception:  # pragma: no cover - import path differs when run from scripts/
            try:
                from agents.entity_resolution import EntityResolver  # type: ignore
            except Exception:
                EntityResolver = None  # type: ignore
        if EntityResolver is not None:
            try:
                self.entity_resolver = EntityResolver(
                    self.resolver._name_index, code_to_name=dict(self.resolver._code_to_canonical)
                )
            except Exception:
                self.entity_resolver = None
        if self.entity_resolver is not None and self.cutoff_agent is not None and hasattr(self.cutoff_agent, "merge_code_variants"):
            self.cutoff_agent.merge_code_variants(self.entity_resolver.code_variants)
        # session_id -> institute_code of the college being discussed (for "its placements" follow-ups). Bounded.
        self._active_institute: Dict[str, Tuple[str, str]] = {}
        # session_id -> what the last cutoff/trend answer was about, for "what about round 2?" follow-ups. Bounded.
        self._last_slots: Dict[str, Dict[str, Any]] = {}

        # Phase 3 Admission Intelligence services
        self.rules_engine = AdmissionRulesEngine() if AdmissionRulesEngine is not None else None
        if cutoff_agent is not None and CutoffAnalyzer is not None:
            self.cutoff_analyzer = CutoffAnalyzer(cutoff_agent)
            self.recommendation_engine = RecommendationEngine(cutoff_agent, self.rules_engine)
            self.option_planner = OptionFormPlanner(self.recommendation_engine)
        else:
            self.cutoff_analyzer = None
            self.recommendation_engine = None
            self.option_planner = None

        self.query_parser = QueryIntelligenceParser(llm_callable=None) if QueryIntelligenceParser is not None else None
        self.memory_store = ConversationMemoryStore() if ConversationMemoryStore is not None else None
        self.discovery_service = StructuredCollegeDiscoveryService(cutoff_agent) if (StructuredCollegeDiscoveryService is not None and cutoff_agent is not None) else None
        self.branch_service = BranchTaxonomyService() if BranchTaxonomyService is not None else None
        self.popularity_service = PopularityRankingService() if PopularityRankingService is not None else None
        self.roi_service = ROIService() if ROIService is not None else None
        self.ml_inference_service = MLInferenceService() if MLInferenceService is not None else None
        self._conv_context: Dict[str, Any] = {}
        self._current_session_id: str = "default_session" 
        # Language of the answer being built (en | mr | hi), set per request from student_context.
        self._lang: str = "en"

        # Load ML predictive models (HistGradientBoostingRegressor)
        self._tabular_models_loaded = False
        self._rank_model = None
        self._pct_model = None
        self._encoder_info = None
        try:
            import joblib
            proj_root = Path(__file__).resolve().parent.parent.parent
            art_dir = proj_root / "model_artifacts"
            rank_p = art_dir / "cutoff_regressor_rank.joblib"
            pct_p = art_dir / "cutoff_regressor_percentile.joblib"
            enc_p = art_dir / "label_encoders.joblib"
            if rank_p.exists() and pct_p.exists() and enc_p.exists():
                self._rank_model = joblib.load(rank_p)
                self._pct_model = joblib.load(pct_p)
                self._encoder_info = joblib.load(enc_p)
                self._tabular_models_loaded = True
        except Exception:
            pass

    # ------------------------------------------------------------ localisation
    @property
    def _lng(self) -> str:
        return getattr(self, "_lang", "en") or "en"

    def _t(self, key: str, **kw) -> str:
        """Answer line ``key`` in the language of the current request (English text is unchanged)."""
        return _i18n().t(key, self._lng, **kw)

    def _term(self, value: Any) -> str:
        """Data value (status, stream, list type ...) for display; unchanged in English."""
        return value if self._lng == "en" else _i18n().term(value, self._lng)

    @property
    def _name_index(self) -> Dict[str, Dict[str, Optional[str]]]:
        """Backward compatibility property returning underlying name dictionary."""
        return self.resolver._name_index

    def resolve_college(self, query_text: str, cutoff: float = 0.5) -> Tuple[Optional[str], Optional[str], float]:
        """Backward compatible signature: returns (institute_code, matched_name, score)."""
        res = self.resolver.resolve(query_text, fuzzy_cutoff=cutoff)
        if res.matched:
            return res.institute_code, res.institute_name, res.confidence
        return None, None, 0.0

    def classify_intent(self, question: str) -> str:
        """Rule-based question intent classifier: 'cutoff', 'trend', 'option_plan', 'info', or 'both'."""
        q = question.lower()
        wants_trend = any(k in q for k in TREND_KEYWORDS)
        wants_plan = any(k in q for k in OPTION_PLAN_KEYWORDS)
        wants_cutoff = any(k in q for k in CUTOFF_KEYWORDS)
        wants_info = any(k in q for k in INFO_KEYWORDS)
        if wants_plan:
            return "option_plan"
        if wants_trend:
            return "trend"
        if wants_cutoff and wants_info:
            return "both"
        if wants_cutoff:
            return "cutoff"
        if wants_info:
            return "info"
        return "info"  # Safer default than silently returning nothing

    def extract_category(self, question: str) -> Optional[str]:
        m = re.search(r"\b([GL]?(?:OPEN|SC|ST|OBC|NT1|NT2|NT3|VJ|SBC|SEBC)[SHO]?|TFWS|EWS|AI)\b", question, re.I)
        return m.group(1).upper() if m else None

    def extract_round(self, question: str) -> Optional[int]:
        m = re.search(r"\bround\s*(I{1,3}|IV|[1-4])\b", question, re.I)
        if not m:
            return None
        token = m.group(1).upper()
        roman = {"I": 1, "II": 2, "III": 3, "IV": 4}
        return roman.get(token, int(token) if token.isdigit() else None)

    def extract_academic_year(self, question: str) -> Optional[str]:
        m = re.search(r"\b(20[0-9]{2}-[0-9]{2})\b", question)
        return m.group(1) if m else None

    def extract_branch(self, question: str, institute_code: Optional[str]) -> Optional[str]:
        """Matches the question against this specific college's own branch list.

        First short forms students use (ENTC, IT, CSE, mech, AI&DS...), then overlap on distinctive
        discipline words ('computer', 'civil', 'aerospace'), never on generic ones ('engineering') or on
        words from the college's own name (some parsed branch names carry pieces of it, e.g.
        "Civil Engineering Pune"). Ties go to the branch listed in more years, then the shorter name.
        """
        if self.cutoff_agent is None or not institute_code:
            return None
        branches = self.cutoff_agent.list_branches(institute_code)
        if not branches:
            return None
        years = self.cutoff_agent.years_available(institute_code)
        by_year = getattr(self.cutoff_agent, "_by_code", {}).get(str(institute_code), {})
        name_words: Set[str] = set()
        seen_in: Dict[str, int] = {}
        for y in years:
            college = by_year.get(y) or {}
            name_words.update(w for w in re.findall(r"[a-z]+", (college.get("institute_name") or "").lower()) if len(w) > 2)
            for b in college.get("branches", []):
                if b.get("branch"):
                    seen_in[b["branch"]] = seen_in.get(b["branch"], 0) + 1

        def best_of(cands: List[str]) -> Optional[str]:
            return min(cands, key=lambda b: (-seen_in.get(b, 0), len(b))) if cands else None

        q_low = question.lower()
        named = [b for b in branches if b.lower() in q_low]
        if named:
            return max(named, key=len)
        for pattern, needed in BRANCH_SHORT_FORMS:
            if re.search(pattern, question):
                hits = [b for b in branches if all(w in b.lower() for w in needed)]
                if hits:
                    return best_of(hits)

        q_words = [w for w in re.findall(r"[a-zA-Z]+", question.lower()) if len(w) > 2]
        q_distinctive = set(q_words) - GENERIC_BRANCH_STOPWORDS - (name_words - DISCIPLINE_WORDS)
        if not q_distinctive:
            return None

        scored: Dict[str, int] = {}
        for b in branches:
            b_words = [w for w in re.findall(r"[a-zA-Z]+", b.lower()) if len(w) > 2]
            b_distinctive = set(b_words) - GENERIC_BRANCH_STOPWORDS - (name_words - DISCIPLINE_WORDS)
            overlap = len(q_distinctive & b_distinctive)
            if overlap:
                scored[b] = overlap
        if not scored:
            return None
        top = max(scored.values())
        return best_of([b for b, v in scored.items() if v == top])

    def _requested_branch_in_query(self, question: str) -> Optional[str]:
        """Check if user query mentions a specific engineering discipline and return its clean canonical title."""
        q_lower = question.lower()
        # 1. Check known disciplines first (avoids greedy regex eating preceding cutoff/range words)
        for disc, canonical_name in sorted(KNOWN_DISCIPLINES.items(), key=lambda x: len(x[0]), reverse=True):
            pattern = rf"\b{re.escape(disc)}(?:\s+engineering|\s+technology)?\b"
            if re.search(pattern, q_lower):
                return canonical_name

        # 2. Search for discipline phrases preceding engineering/technology/tech/branch
        matches = list(re.finditer(r"\b([a-zA-Z\s]{2,40}?)\s+(engineering|technology|tech|branch)\b", question, re.I))
        for m in matches:
            prefix_raw = m.group(1).strip()
            suffix_raw = m.group(2).strip().lower()
            tokens = [t for t in prefix_raw.split() if t]

            # Strip leading conversational / query grammar stopwords
            while tokens and tokens[0].lower() in LEADING_BRANCH_QUERY_WORDS:
                tokens.pop(0)

            if not tokens:
                continue

            # Discard matches that are parts of college names (e.g. "Government College of Engineering")
            if any(t.lower() in COLLEGE_STOPWORDS for t in tokens):
                continue

            clean_stem = " ".join(tokens)
            stem_lower = clean_stem.lower()

            # Check if any distinctive branch token is present
            stem_tokens = set(stem_lower.split()) - GENERIC_BRANCH_STOPWORDS
            if not stem_tokens and stem_lower not in KNOWN_DISCIPLINES:
                continue

            # Determine canonical formatted name
            if suffix_raw == "branch":
                if stem_lower.endswith("engineering") or stem_lower.endswith("technology"):
                    return _format_branch_title(clean_stem)
                if stem_lower in KNOWN_DISCIPLINES:
                    return KNOWN_DISCIPLINES[stem_lower]
                return f"{_format_branch_title(clean_stem)} Engineering"

            suffix_title = "Engineering" if suffix_raw in ("engineering", "tech") else "Technology"
            if clean_stem.lower().endswith(suffix_title.lower()):
                return _format_branch_title(clean_stem)

            return f"{_format_branch_title(clean_stem)} {suffix_title}"

        return None

    def _handle_cross_college_query(self, question: str) -> Optional[Dict[str, Any]]:
        """Handles multi-college search, cutoff filtering, or shortlist requests."""
        q_lower = question.lower()

        # 1. Check for percentile range: between X and Y
        min_perc, max_perc = None, None
        m_range = re.search(r"between\s+(\d+(?:\.\d+)?)\s*(?:and|to)\s*(\d+(?:\.\d+)?)\s*(?:percentile|%)?", q_lower)
        if m_range:
            min_perc = float(m_range.group(1))
            max_perc = float(m_range.group(2))
        else:
            m_below = re.search(r"(?:below|under|less than|within)\s+(\d+(?:\.\d+)?)\s*(?:percentile|%)", q_lower)
            if m_below:
                max_perc = float(m_below.group(1))
            m_above = re.search(r"(?:above|greater than|at least)\s+(\d+(?:\.\d+)?)\s*(?:percentile|%)", q_lower)
            if m_above:
                min_perc = float(m_above.group(1))

        # 2. Check for rank range
        min_rank, max_rank = None, None
        m_rank_above = re.search(r"(?:closing\s+)?rank\s*(?:above|greater than|>=|>)\s*([\d,]+)", q_lower)
        if m_rank_above:
            min_rank = int(m_rank_above.group(1).replace(",", ""))
        m_rank_below = re.search(r"(?:closing\s+)?rank\s*(?:below|less than|<=|<)\s*([\d,]+)", q_lower)
        if m_rank_below:
            max_rank = int(m_rank_below.group(1).replace(",", ""))

        category = self.extract_category(question)
        branch = self._requested_branch_in_query(question)
        branch_stem = branch
        if branch and "computer" in branch.lower():
            branch_stem = "Computer"
        elif branch and branch.endswith(" Engineering"):
            branch_stem = branch[:-12].strip()

        year = self.extract_academic_year(question)
        round_no = self.extract_round(question)

        # If numerical cutoff search criteria exist and cutoff_agent supports find_colleges
        if (min_perc is not None or max_perc is not None or min_rank is not None or max_rank is not None) and self.cutoff_agent and hasattr(self.cutoff_agent, "find_colleges"):
            matches = self.cutoff_agent.find_colleges(
                min_percentile=min_perc,
                max_percentile=max_perc,
                min_rank=min_rank,
                max_rank=max_rank,
                branch_query=branch_stem,
                category=category,
                year=year,
                round_no=round_no,
                limit=15,
            )
            if matches:
                evidence_text = self.cutoff_agent.as_evidence_text(matches)
                return {
                    "status": "evidence_only",
                    "intent": "cutoff",
                    "query_type": "cross_college_search",
                    "matched_college": f"Multiple Institutes ({len(matches)} matching cutoffs)",
                    "institute_code": None,
                    "record_id": None,
                    "evidence": "CROSS-COLLEGE CUTOFF EVIDENCE:\n" + evidence_text,
                    "total_matches": len(matches),
                }
            else:
                def _b(v):  # open bound: "None" in English (unchanged), a dash otherwise
                    return v if (v is not None or self._lng == "en") else "—"
                criteria_str = []
                if branch: criteria_str.append(self._t("crit_branch", v=branch))
                if category: criteria_str.append(self._t("crit_category", v=category))
                if min_perc is not None or max_perc is not None: criteria_str.append(self._t("crit_percentile", a=_b(min_perc), b=_b(max_perc)))
                if min_rank is not None or max_rank is not None: criteria_str.append(self._t("crit_rank", a=_b(min_rank), b=_b(max_rank)))
                if year: criteria_str.append(self._t("crit_year", v=year))
                if round_no: criteria_str.append(self._t("crit_round", v=round_no))
                return {
                    "status": "unavailable",
                    "intent": "cutoff",
                    "query_type": "cross_college_search",
                    "matched_college": None,
                    "institute_code": None,
                    "record_id": None,
                    "message": self._t("cross_none", criteria=", ".join(criteria_str)),
                    "evidence": "CUTOFF EVIDENCE:\nNo matching cutoff records found across colleges.",
                }

        # If it's a general shortlist / recommendation query without a score already given:
        # Only trigger clarification when the parsed query has NO percentile or rank (Bug-Fix-3).
        # Bug-Fix-3: use locally-extracted score variables — no 'parsed' in this scope
        _has_score_local = (
            min_perc is not None or max_perc is not None or
            min_rank is not None or max_rank is not None or
            bool(re.search(r'\b(\d{1,3}\.\d+)\s*(?:percentile|%|pct)\b', q_lower))
        )
        if any(k in q_lower for k in ['shortlist', 'recommend', 'give me a list', 'which options', 'chances', 'attainable', 'safe']) and not _has_score_local:
            return {
                "status": "needs_clarification",
                "intent": "option_plan",
                "query_type": "shortlist_request",
                "matched_college": None,
                "institute_code": None,
                "record_id": None,
                "message": self._t("cross_clarify"),
                "candidates": [],
            }

        return None

    def _handle_personalized_student_query(self, question: str, student_context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Synthesize personalized, grounded admission advice based on authenticated student onboarding profile."""
        q_lower = question.lower()
        name = student_context.get("name") or self._t("student")
        raw_cat = str(student_context.get("category") or "OPEN").strip().upper()
        raw_pct = student_context.get("percentage") or student_context.get("percentile")
        try:
            pct = float(raw_pct)
        except (TypeError, ValueError):
            # No percentile in the profile: never assume one. The normal pipeline answers instead.
            return None
        district = student_context.get("district") or "Maharashtra"
        stream = student_context.get("stream") or "Science (PCM)"
        ambitions = student_context.get("ambitions") or ""

        # Map to CET CAP Category Token
        if "OBC" in raw_cat:
            cat_token = "GOBCS"
        elif "SC" in raw_cat:
            cat_token = "GSCS"
        elif "ST" in raw_cat:
            cat_token = "GSTS"
        elif "TFWS" in raw_cat:
            cat_token = "TFWS"
        elif "EWS" in raw_cat:
            cat_token = "EWS"
        else:
            cat_token = "GOPENS"

        # 1. TFWS Eligibility Queries
        if "tfws" in q_lower or "tuition fee waiver" in q_lower or "fee waiver" in q_lower:
            msg = self._t("tfws_msg", name=name, cat=raw_cat, district=self._term(district))
            return {
                "status": "answered",
                "query_type": "personalized_eligibility",
                "matched_college": None,
                "total_matches": 1,
                "message": msg,
                "evidence": f"TFWS Rules: Category={raw_cat}, Statutory Income Limit <= 8,00,000 INR, 5% supernumerary seats.",
                "student_context_applied": True
            }

        # 2. Recommendation / Shortlist Queries
        if self.cutoff_agent and hasattr(self.cutoff_agent, "find_colleges"):
            branch_q = "Computer" if ("pcm" in stream.lower() or "tech" in str(student_context).lower()) else "Engineering"
            min_p = max(0.0, pct - 10.0)
            max_p = min(100.0, pct + 3.0)

            matches = self.cutoff_agent.find_colleges(
                min_percentile=min_p,
                max_percentile=max_p,
                branch_query=branch_q,
                category=cat_token,
                limit=8
            )
            if not matches:
                # Try fallback category GOPENS if specific quota yielded few
                matches = self.cutoff_agent.find_colleges(
                    min_percentile=min_p,
                    max_percentile=max_p,
                    branch_query=branch_q,
                    category="GOPENS",
                    limit=8
                )

            if matches:
                lines = [
                    self._t("pers_title", name=name),
                    self._t("pers_cat", cat=raw_cat, token=cat_token),
                    self._t("pers_score", pct=f"{pct:.1f}"),
                    self._t("pers_stream", stream=self._term(stream)),
                    self._t("pers_region", district=self._term(district)),
                    "",
                    self._t("pers_options"),
                ]
                ev_lines = []
                for idx, m in enumerate(matches, 1):
                    c_name = m.get("institute_name", "College")
                    code = m.get("institute_code", "")
                    b = m.get("branch", branch_q)
                    cp = m.get("closing_percentile", "N/A")
                    cr = m.get("closing_rank", "N/A")
                    lines.append(self._t("pers_item", idx=idx, name=c_name, code=code, branch=b))
                    lines.append(self._t("pers_item_cut", pct=cp, rank=cr, quota=m.get('category', cat_token)))
                    ev_lines.append(f"[{m.get('source_file', 'CUTOFF-EV')}] {code}: {c_name} - {b} ({m.get('category', cat_token)}) - Cutoff: {cp}")

                lines.append(self._t("pers_advice"))
                return {
                    "status": "answered",
                    "query_type": "personalized_recommendation",
                    "matched_college": None,
                    "total_matches": len(matches),
                    "message": "\n".join(lines),
                    "evidence": "\n".join(ev_lines),
                    "student_context_applied": True
                }

        return None

    def predict_next_year_cutoff(
        self,
        institute_code: str,
        course_code: Optional[str] = None,
        seat_type: str = "GOPENS",
        cap_round: int = 1,
        stage: int = 1,
        list_type: str = "CAP",
        diagnostic: bool = False,
    ) -> Dict[str, Any]:
        """Predict expected next-year (2026-27) closing cutoff percentile and rank via audited ML service."""
        if self.ml_inference_service is not None and self.ml_inference_service.is_loaded:
            res = self.ml_inference_service.predict(
                institute_code=institute_code,
                course_code=course_code,
                seat_type=seat_type,
                cap_round=cap_round,
                stage=stage,
                list_type=list_type,
                diagnostic=diagnostic,
            )
            return res.to_dict()
        return {"predicted": False, "status": "model_not_loaded"}

    def _handle_multi_college_discovery(
        self,
        question: str,
        parsed: Dict[str, Any],
        student_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Discovery engine for multi-college searches based on location, percentile/rank, branch, and category."""
        location = parsed.get("location")
        percentile = parsed.get("percentile")
        rank = parsed.get("rank")
        category = parsed.get("category")
        preferred_branches = parsed.get("preferred_branches")

        # Pull from student_context BEFORE clarification check when omitted from query
        if student_context:
            if not location and student_context.get("district") and student_context.get("district") != "Maharashtra":
                location = student_context["district"]
            if percentile is None:
                raw_p = student_context.get("percentile") or student_context.get("percentage")
                if raw_p is not None:
                    try:
                        percentile = float(raw_p)
                    except Exception:
                        pass
            if not category and student_context.get("category"):
                raw_c = str(student_context["category"]).upper()
                category = "GOPENS" if "OPEN" in raw_c else raw_c
            if not preferred_branches and student_context.get("preferred_branches"):
                preferred_branches = list(student_context["preferred_branches"])

        category = category or "GOPENS"
        preferred_branches = preferred_branches or ["Computer Engineering"]

        # If no score/rank and no location provided, request clarification to build personalized shortlist:
        if percentile is None and rank is None and not location:
            return {
                "status": "needs_clarification",
                "intent": "option_plan",
                "query_type": "shortlist_request",
                "matched_college": None,
                "institute_code": None,
                "record_id": None,
                "message": self._t("disc_clarify"),
                "candidates": [],
            }

        # Determine percentile or rank search bounds
        min_p, max_p = None, None
        min_r, max_r = None, None
        if percentile is not None:
            min_p = max(0.0, percentile - 4.5)
            max_p = min(100.0, percentile + 2.5)
        elif rank is not None:
            min_r = max(1, int(rank * 0.7))
            max_r = int(rank * 1.35)
        else:
            min_p = 80.0
            max_p = 99.9

        branch_stem = "Computer"
        if preferred_branches:
            b_first = preferred_branches[0].lower()
            if "computer" in b_first or "cse" in b_first or "cs" in b_first:
                branch_stem = "Computer"
            elif "information" in b_first or "it" in b_first:
                branch_stem = "Information Technology"
            elif "mechanical" in b_first:
                branch_stem = "Mechanical"
            elif "civil" in b_first:
                branch_stem = "Civil"
            elif "electrical" in b_first:
                branch_stem = "Electrical"
            elif "telecommunication" in b_first or "entc" in b_first:
                branch_stem = "Electronics"

        req_count = parsed.get("requested_unique_colleges") or 30
        feasibility_filter = parsed.get("feasibility_filter")

        # TASK 4: Structured College Discovery (Exhaustive Master Enumeration)
        disco_results = None
        if getattr(self, "discovery_service", None) is not None:
            disco_results = self.discovery_service.discover_colleges(
                location=location,
                preferred_branches=preferred_branches,
                category=category,
                percentile=percentile,
                rank=rank,
                requested_unique_colleges=req_count,
                feasibility_filter=feasibility_filter,
            )

        deduped: List[Dict[str, Any]] = []
        if disco_results and disco_results.get("colleges"):
            for d_col in disco_results["colleges"]:
                deduped.append({
                    "institute_code": d_col.institute_code,
                    "institute_name": d_col.institute_name,
                    "branch": d_col.matching_branches[0].canonical_name if d_col.matching_branches else f"{branch_stem} Engineering",
                    "category": category,
                    "closing_percentile": d_col.best_cutoff_percentile,
                    "closing_rank": d_col.best_closing_rank,
                    "academic_year": d_col.matching_branches[0].academic_year if d_col.matching_branches else "2023-24",
                    "round": d_col.matching_branches[0].round_no if d_col.matching_branches else 1,
                    "matching_branches": [b.canonical_name for b in d_col.matching_branches],
                    "total_matching_branches": d_col.total_matching_branches,
                    "evidence_id": d_col.evidence_id,
                    # Bug-Fix-6c: propagate historical cutoffs collected by discover_colleges
                    "historical_cutoffs": getattr(d_col, "historical_cutoffs", None) or d_col.__dict__.get("historical_cutoffs", {}),
                    "fee_data": getattr(d_col, "fee_data", None) or d_col.__dict__.get("fee_data"),
                    "placement_data": getattr(d_col, "placement_data", None) or d_col.__dict__.get("placement_data"),
                    "popularity_score": getattr(d_col, "popularity_score", None) or d_col.__dict__.get("popularity_score"),
                    "choice_code": getattr(d_col, "choice_code", None) or (d_col.matching_branches[0].choice_code if d_col.matching_branches else None),
                })
        else:
            matches: List[Dict[str, Any]] = []
            if self.cutoff_agent and hasattr(self.cutoff_agent, "find_colleges"):
                matches = self.cutoff_agent.find_colleges(
                    min_percentile=min_p,
                    max_percentile=max_p,
                    min_rank=min_r,
                    max_rank=max_r,
                    branch_query=branch_stem,
                    category=category,
                    location=location,
                    limit=req_count,
                )

            # Deduplicate by institute_code
            seen_inst = set()
            for m in matches:
                code = m.get("institute_code")
                if not code or code == "N/A" or code in seen_inst:
                    continue
                seen_inst.add(code)
                deduped.append(m)

        # Build college items enriched with ML predictions, ChromaDB vectors, and ROI
        college_list: List[Dict[str, Any]] = []
        for c in deduped:
            code = str(c.get("institute_code")).zfill(5)
            name = c.get("institute_name", "College")
            b_name = c.get("branch", f"{branch_stem} Engineering")
            # Task 6 fix: keep None when data is missing; never fabricate 0.0/0
            _raw_pct = c.get("closing_percentile")
            _raw_rk = c.get("closing_rank")
            hist_pct = float(_raw_pct) if _raw_pct is not None else None
            hist_rk = int(_raw_rk) if _raw_rk is not None else None

            # Predict Next-Year (2026-27) expected cutoff using audited ML service
            pred_info = self.predict_next_year_cutoff(code, course_code=c.get("course_code"), seat_type=category)
            pred_pct = pred_info.get("predicted_percentile") if pred_info.get("predicted") else None
            pred_rk = pred_info.get("predicted_rank") if pred_info.get("predicted") else None
            if pred_pct is not None and hist_pct is not None and abs(pred_pct - hist_pct) > MAX_PREDICTION_GAP:
                # The model disagrees badly with the latest official cutoff (e.g. ~92.8 for VJTI Computer,
                # which has closed above 99.9 every year): show no prediction rather than a misleading one.
                pred_pct, pred_rk = None, None

            autonomy = "Affiliated"
            if "autonomous" in name.lower():
                autonomy = "Autonomous"
            elif "government" in name.lower() or "govt" in name.lower():
                autonomy = "Government"

            # Task 8: Popularity ranking with evidence - strictly eliminate fabricated scores
            if self.popularity_service is not None:
                if c.get("popularity_score") is not None and isinstance(c.get("popularity_score"), (int, float)):
                    pop_score = float(c["popularity_score"])
                    pop_avail = True
                    pop_explanation = f"Popularity score evaluated at {pop_score:.1f}/100 from verified applicant preference and demand signals."
                    alt_metric_name = "Verified Applicant Preference Composite Score"
                    alt_metric_val = pop_score
                else:
                    pop_ev = self.popularity_service.evaluate_college(
                        institute_code=code,
                        institute_name=name,
                        cutoff_percentile=hist_pct,
                        closing_rank=hist_rk
                    )
                    pop_score = pop_ev.popularity_score
                    pop_avail = pop_ev.is_available
                    pop_explanation = pop_ev.explanation
                    alt_metric_name = pop_ev.alternative_metric_name
                    alt_metric_val = pop_ev.alternative_metric_value
            else:
                pop_score = None
                pop_avail = False
                pop_explanation = "Popularity data unavailable (no verified applicant preference records)."
                alt_metric_name = "Historical Closing Cutoff Competitiveness (Round 1 GOPENS Percentile)"
                alt_metric_val = hist_pct

            # Task 9: Sourced, explainable ROI evaluation
            if self.roi_service is not None:
                roi_eval = self.roi_service.evaluate_college(c)
                roi_tier = roi_eval.display_summary
                roi_computable = roi_eval.is_computable
                roi_ratio = roi_eval.ratio_proxy
                roi_limitations = roi_eval.limitations
            else:
                roi_tier = "Not Computable (Data unavailable)"
                roi_computable = False
                roi_ratio = None
                roi_limitations = ["ROI service unavailable."]

            # Stage 4: Deterministic transparent tiers (Reach, Target, Safety)
            # Use candidate's own pre-stratified tier if available, or compute dynamically
            if c.get("tier") in ("Reach", "Target", "Safety"):
                tier = c["tier"]
            elif percentile is not None and hist_pct is not None:
                delta = percentile - hist_pct
                if delta < -2.0:
                    tier = "Reach"
                elif -2.0 <= delta <= 2.5:
                    tier = "Target"
                else:
                    tier = "Safety"
            elif rank is not None and hist_rk is not None:
                if rank < int(hist_rk * 0.92):
                    tier = "Reach"
                elif int(hist_rk * 0.92) <= rank <= int(hist_rk * 1.15):
                    tier = "Target"
                else:
                    tier = "Safety"
            elif (percentile is not None or rank is not None) and (hist_pct is None and hist_rk is None):
                tier = "Target"
            else:
                tier = "Target"

            # Financial & placement summary strings
            fee_rec = c.get("fee_data") if isinstance(c.get("fee_data"), dict) else {}
            plc_rec = c.get("placement_data") if isinstance(c.get("placement_data"), dict) else {}
            ann_fee_num = fee_rec.get("total_annual_fee") or fee_rec.get("annual_tuition_fee")
            med_pkg_num = plc_rec.get("median_package") or plc_rec.get("average_package") or plc_rec.get("amount")
            ann_fee_str = f"₹{ann_fee_num:,.0f}/yr" if isinstance(ann_fee_num, (int, float)) and ann_fee_num > 0 else "Not available"
            med_pkg_str = f"₹{med_pkg_num/100000:.2f} LPA" if isinstance(med_pkg_num, (int, float)) and med_pkg_num > 0 else "Not available"

            # Category fee concession calculation (MahaDBT / AICTE)
            concession_info = None
            effective_fee_num = ann_fee_num
            effective_fee_str = ann_fee_str
            c_res = None
            try:
                from scripts.college_metrics_service import CategoryConcessionEngine
                if isinstance(ann_fee_num, (int, float)) and ann_fee_num > 0:
                    c_res = CategoryConcessionEngine.calculate_concession(
                        ann_fee_num, category, fee_rec.get("annual_tuition_fee"), fee_rec.get("development_fee"))
                if c_res is not None:
                    concession_info = c_res.to_dict()
                    effective_fee_num = c_res.effective_annual_fee
                    if c_res.waiver_percentage > 0:
                        effective_fee_str = f"₹{effective_fee_num:,.0f}/yr ({c_res.waiver_percentage:.0f}% MahaDBT waiver)"
            except Exception:
                pass

            college_list.append({
                "institute_code": code,
                "institute_name": name,
                "branch": b_name,
                "category": category,
                "city": location or "Maharashtra",
                "district": location or "Maharashtra",
                "autonomy_type": autonomy,
                # Task 6: hist_pct/hist_rk may be None; never fabricate a value
                "cutoff_percentile": hist_pct,
                "closing_rank": hist_rk,
                "predicted_cutoff": pred_pct,
                "predicted_rank": pred_rk,
                "predicted_next_year": "2026-27",
                "popularity_score": pop_score,
                "popularity_available": pop_avail,
                "popularity_explanation": pop_explanation,
                "alternative_metric": alt_metric_name,
                "alternative_metric_value": alt_metric_val,
                "roi_tier": roi_tier,
                "roi_computable": roi_computable,
                "roi_ratio": roi_ratio,
                "roi_limitations": roi_limitations,
                "fee_data": c.get("fee_data"),
                "placement_data": c.get("placement_data"),
                "annual_fee_str": ann_fee_str,
                "effective_annual_fee": effective_fee_num,
                "effective_annual_fee_str": effective_fee_str,
                "concession_data": concession_info,
                "median_pkg_str": med_pkg_str,
                "tier": tier,
                "choice_code": c.get("choice_code"),
                "evidence_id": c.get("evidence_id") or f"EV-{code}-{category}-R1",
                # Bug-Fix-6c: historical cutoffs per year (official CAP data, not fabricated)
                "historical_cutoffs": c.get("historical_cutoffs") or {},
            })

        # Apply backend feasibility_filter BEFORE ranking, numbering, ROI comparison, and PDF export
        if feasibility_filter == "match_safe":
            college_list = [item for item in college_list if item["tier"] in ("Target", "Safety")]
        elif feasibility_filter == "match_only":
            college_list = [item for item in college_list if item["tier"] == "Target"]
        elif feasibility_filter == "safe_only":
            college_list = [item for item in college_list if item["tier"] == "Safety"]

        # Stage 4: Stratify into Reach, Target, Safety and prioritize by ROI & Cutoffs
        reach_colleges = [item for item in college_list if item["tier"] == "Reach"]
        target_colleges = [item for item in college_list if item["tier"] == "Target"]
        safety_colleges = [item for item in college_list if item["tier"] == "Safety"]

        # Sort within tiers:
        # Reach: Highest Cutoff descending, then ROI ratio
        reach_colleges.sort(key=lambda x: (x["cutoff_percentile"] if x["cutoff_percentile"] is not None else -1.0, x["roi_ratio"] or 0.0), reverse=True)
        # Target: Highest ROI Proxy ratio descending (best value first), then Cutoff
        target_colleges.sort(key=lambda x: (x["roi_ratio"] or 0.0, x["cutoff_percentile"] if x["cutoff_percentile"] is not None else -1.0), reverse=True)
        # Safety: Highest ROI Proxy ratio descending, then Popularity score
        safety_colleges.sort(key=lambda x: (x["roi_ratio"] or 0.0, x["popularity_score"] or 0.0), reverse=True)

        organized_list = reach_colleges + target_colleges + safety_colleges
        for p_idx, c_item in enumerate(organized_list, 1):
            c_item["cap_priority"] = p_idx
        college_list = organized_list

        # Store in conversation memory for follow-up questions
        self._conv_context = {
            "last_shortlist": college_list,
            "location": location,
            "category": category,
            "preferred_branches": preferred_branches,
            "percentile": percentile,
            "rank": rank,
            "feasibility_filter": feasibility_filter,
        }
        if getattr(self, "memory_store", None) is not None:
            sid = getattr(self, "_current_session_id", "default_session")
            sess = self.memory_store.get_or_create_session(sid)
            sess.raw_shortlist_dicts = college_list
            sess.last_shortlist = [
                ShortlistRecord(
                    institute_code=str(c.get("institute_code", "")),
                    institute_name=str(c.get("institute_name", "")),
                    branch=str(c.get("branch", "")),
                    category=str(c.get("category", "")),
                    cutoff_percentile=c.get("cutoff_percentile"),
                    closing_rank=c.get("closing_rank"),
                    predicted_cutoff=c.get("predicted_cutoff"),
                    predicted_rank=c.get("predicted_rank"),
                    popularity_score=c.get("popularity_score"),
                    roi_tier=c.get("roi_tier"),
                    tier=c.get("tier"),
                    evidence_id=c.get("evidence_id"),
                )
                for c in college_list
            ]
            sess.profile.update_field("location_preference", location)
            sess.profile.update_field("category_stated", category)
            sess.profile.update_field("percentile", percentile)
            sess.profile.update_field("merit_rank", rank)
            if preferred_branches:
                sess.profile.preferred_branches = preferred_branches
            sess.turn_count += 1
            sess.last_query = question
            self.memory_store.save_session(sess)
            self._conv_context = sess.to_legacy_context()

        target_str = self._t("disc_target_pct", pct=percentile) if percentile is not None else self._t("disc_target_rank", rank=rank)
        loc_str = self._t("disc_in_loc", loc=self._term(location)) if location else ""
        cat_raw = parsed.get("category_raw")
        cat_display = self._t("disc_cat_seat", raw=cat_raw, seat=category) if (cat_raw and cat_raw.upper() != category.upper()) else category
        header_lines = [
            self._t("disc_header", target=target_str, loc=loc_str, cat=cat_display),
            self._t("disc_focus", branches=", ".join(preferred_branches), cat=cat_display, n=len(college_list)),
            "",
            self._t("disc_intro"),
            "",
        ]
        i18n_mod = _i18n() if self._lng != "en" else None

        def _fee(v: Any) -> Any:
            return i18n_mod.localize_fee(v, self._lng) if i18n_mod else v

        def _roi(v: Any) -> Any:
            return i18n_mod.localize_roi(v, self._lng) if i18n_mod else v

        reach_items = [c for c in college_list if c["tier"] == "Reach" or "reach" in str(c["tier"]).lower()]
        comp_items = [c for c in college_list if c["tier"] == "Target" or "competitive" in str(c["tier"]).lower()]
        safe_items = [c for c in college_list if c["tier"] == "Safety" or "attainable" in str(c["tier"]).lower()]

        def _format_group(title: str, items: List[Dict[str, Any]], desc: str) -> List[str]:
            if not items:
                return []
            out = [f"#### {title}", f"*{desc}*", ""]
            # Full details for the first few only: the table above, the cards and the PDF list every college,
            # and a 30-college answer in full detail is too long to read (and was cut off).
            for i, c in enumerate(items[:DISC_DETAIL_PER_TIER], 1):
                p_num = c.get("cap_priority", i)
                if c.get("popularity_score") is not None:
                    pop_display = f"{c['popularity_score']:.1f}/100"
                else:
                    pop_display = self._t("data_unavailable")
                if c.get("predicted_cutoff") is not None and c.get("predicted_rank") is not None:
                    pred_str = self._t("disc_pred", pct=f"{c['predicted_cutoff']:.2f}", rank=f"{c['predicted_rank']:,}")
                else:
                    pred_str = self._t("disc_pred_none")
                # Build compact historical cutoffs table
                hist_cuts = c.get("historical_cutoffs") or {}
                if hist_cuts:
                    hist_lines = []
                    for yr_key in sorted(hist_cuts.keys())[-DISC_HISTORY_ENTRIES:]:
                        hc = hist_cuts[yr_key]
                        pct_v = hc.get("closing_percentile")
                        rnk_v = hc.get("closing_rank")
                        ev_v = hc.get("evidence_id", "")
                        pct_s = f"{pct_v:.2f}%" if pct_v else "—"
                        rnk_s = f"#{rnk_v:,}" if rnk_v else "—"
                        ev_s = f" `[{ev_v}]`" if ev_v else ""
                        hist_lines.append(f"{yr_key}: {pct_s} ({rnk_s}){ev_s}")
                    hist_display = " | ".join(hist_lines)
                    hist_str = self._t("disc_hist", cat=c['category'], branch=c['branch'], hist=hist_display)
                else:
                    hist_str = self._t("disc_hist_none")

                cut_pct_display = f"{c['cutoff_percentile']:.2f}%" if c['cutoff_percentile'] is not None else self._t("disc_cut_pending")
                cut_rk_display = self._t("disc_closing_rank", rank=f"{c['closing_rank']:,}") if c['closing_rank'] is not None else self._t("disc_allot_open")
                fee_display = _fee(c.get("effective_annual_fee_str") or c.get("annual_fee_str", "FRA Approved"))
                plc_display = _fee(c.get("median_pkg_str", "Not available"))

                choice_display = self._t("disc_choice", code=c['choice_code']) if c.get('choice_code') else ""
                out.append(
                    self._t("disc_pref_head", p=p_num, name=c['institute_name'], code=c['institute_code'], choice=choice_display)
                    + self._t("disc_pref_branch", branch=c['branch'], cut=cut_pct_display, rank=cut_rk_display)
                    + hist_str
                    + self._t("disc_pref_pred", pred=pred_str)
                    + self._t("disc_pref_pop", pop=pop_display, roi=_roi(c['roi_tier']))
                    + self._t("disc_pref_fin", fee=fee_display, pkg=plc_display, auto=self._term(c.get('autonomy_type', 'Affiliated')))
                )
            if len(items) > DISC_DETAIL_PER_TIER:
                out.append(self._t("disc_more", n=len(items) - DISC_DETAIL_PER_TIER))
            out.append("")
            return out

        body_lines = []
        body_lines.extend(_format_group(self._t("disc_reach_title"), reach_items, self._t("disc_reach_desc")))
        body_lines.extend(_format_group(self._t("disc_target_title"), comp_items, self._t("disc_target_desc")))
        body_lines.extend(_format_group(self._t("disc_safety_title"), safe_items, self._t("disc_safety_desc")))

        footer_lines = [
            "---",
            self._t("disc_pdf_footer"),
        ]

        # Build Master Comparison Summary Table (Section 10 Output Contract)
        summary_table_lines = [
            self._t("disc_matrix_title"),
            self._t("disc_matrix_header"),
            "| :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
        ]
        for c in college_list[:DISC_TABLE_ROWS]:
            p_idx = c.get("cap_priority", "-")
            c_code = c.get("institute_code", "-")
            c_name = c.get("institute_name", "-")
            tier_val = c.get("tier", "Target")
            if tier_val == "Reach":
                tier_badge = self._t("disc_badge_reach")
            elif tier_val == "Safety":
                tier_badge = self._t("disc_badge_safety")
            else:
                tier_badge = self._t("disc_badge_target")

            cut_p = f"{c['cutoff_percentile']:.2f}%" if c.get("cutoff_percentile") is not None else self._t("pending")
            if c.get("predicted_cutoff") is not None:
                pred_p = f"~{c['predicted_cutoff']:.2f}%"
            else:
                pred_p = self._t("unavailable")

            fee_p = _fee(c.get("effective_annual_fee_str") or c.get("annual_fee_str", "FRA Approved"))
            pkg_p = _fee(c.get("median_pkg_str", "Not available"))
            auto_p = self._term(c.get("autonomy_type", "Affiliated"))
            ev_p = f"`{c.get('evidence_id', 'CAP-Record')}`"

            summary_table_lines.append(
                f"| #{p_idx} | `{c_code}` | {c_name} | {tier_badge} | {cut_p} | {pred_p} | {fee_p} | {pkg_p} | {auto_p} | {ev_p} |"
            )
        if len(college_list) > DISC_TABLE_ROWS:
            summary_table_lines.append("")
            summary_table_lines.append(self._t("disc_table_more", n=len(college_list) - DISC_TABLE_ROWS))
        summary_table_lines.append("")

        full_message = "\n".join(header_lines + summary_table_lines + body_lines + footer_lines)

        ev_items = [
            f"[{c['evidence_id']}] {c['institute_code']}: {c['institute_name']} - {c['branch']} ({c['category']}) - Hist: {c['cutoff_percentile']}% (Rank {c['closing_rank']}), ML Pred (2026-27): {c['predicted_cutoff']}%"
            for c in college_list[:12]
        ]
        evidence_text = "CROSS-COLLEGE CUTOFF & ML PREDICTION EVIDENCE:\n" + "\n".join(ev_items)

        status_mode = "answered" if self.llm_call else "evidence_only"
        return {
            "status": status_mode,
            "intent": "multi_college_discovery",
            "query_type": "multi_college_discovery",
            "request_id": self._current_session_id,
            "session_id": self._current_session_id,
            "parsed_student_profile": {
                "percentile": percentile,
                "merit_rank": rank,
                "category": cat_raw or category,
                "normalized_seat_code": category,
                "location": location,
                "preferred_branches": preferred_branches,
            },
            "geographic_scope": location or "Maharashtra",
            "requested_unique_colleges": parsed.get("requested_unique_colleges") or parsed.get("requested_count") or 30,
            "actual_unique_colleges_count": len(college_list),
            "ranking_method": "Historical Closing Cutoff Competitiveness (Round 1 GOPENS Percentile)",
            "matched_college": f"Multiple Colleges ({len(college_list)} institutes in {location or 'Maharashtra'})",
            "institute_code": None,
            "total_matches": len(college_list),
            "shortlist": college_list,
            "ordered_colleges": college_list,
            "interleaved_options": disco_results.get("interleaved_options", []) if disco_results else [],
            "offer_pdf": True,
            "message": full_message,
            "evidence": evidence_text,
            "citations": [
                "Government of Maharashtra State Common Entrance Test Cell (CET Cell)",
                "Official Centralized Admission Process (CAP) Cutoff Gazettes (2020-2025)",
            ],
            "warnings": [
                "Admission allotment depends strictly on official CET Cell merit lists and student submitted option forms.",
                "Cutoff percentiles represent past historical benchmarks and do not guarantee future admission.",
            ],
        }

    def _handle_shortlist_cutoff_analysis(self, question: str, parsed: Dict[str, Any]) -> Dict[str, Any]:
        """Provides multi-year (6-year) historical cutoff breakdown for colleges in the current shortlist."""
        shortlist = self._conv_context.get("last_shortlist") or []
        if not shortlist:
            return {
                "status": "answered",
                "intent": "cutoff_analysis",
                "message": self._t("cut_no_shortlist"),
                "evidence": "No active college shortlist found in session context."
            }

        lines = [
            self._t("cut_title"),
            self._t("cut_intro"),
            ""
        ]
        ev_lines = []

        top_colleges = shortlist[:5]
        for idx, col in enumerate(top_colleges, 1):
            code = col["institute_code"]
            name = col["institute_name"]
            branch = col["branch"]
            cat = col["category"]

            records = self.cutoff_agent.get_cutoffs(code, branch_query=branch, category=cat) if self.cutoff_agent else []
            lines.append(self._t("cut_college", idx=idx, name=name, code=code))
            lines.append(self._t("cut_branch_quota", branch=branch, cat=cat))

            if records:
                by_year = {}
                for r in records:
                    y = r.get("academic_year")
                    if y and y not in by_year:
                        by_year[y] = r

                table_rows = []
                for yr in ["2025-26", "2024-25", "2023-24", "2022-23", "2021-22", "2020-21"]:
                    if yr in by_year:
                        rec = by_year[yr]
                        # Task 6 fix: guard None rank/percentile before formatting
                        _rk6 = rec.get('closing_rank')
                        _pct6 = rec.get('closing_percentile')
                        _rk_disp = f'#{_rk6:,}' if _rk6 is not None else 'N/A'
                        _pct_disp = f'{_pct6}%' if _pct6 is not None else 'N/A'
                        table_rows.append(self._t("cut_row", yr=yr, rnd=rec.get('round', 1), pct=_pct_disp, rank=_rk_disp))
                        ev_lines.append(f"[{rec.get('evidence_id')}] {yr} {code} {name}: {_pct_disp} (Rank {_rk_disp})")

                if table_rows:
                    lines.append(self._t("cut_table_header"))
                    lines.append("|---|---|---|---|")
                    lines.extend(table_rows)
                else:
                    lines.append(self._t("cut_latest", pct=col['cutoff_percentile'], rank=f"{col['closing_rank']:,}"))
            else:
                lines.append(self._t("cut_baseline", pct=col['cutoff_percentile'], rank=f"{col['closing_rank']:,}"))
            lines.append("")

        lines.append("---")
        lines.append(self._t("cut_insight"))

        return {
            "status": "answered",
            "intent": "cutoff_analysis",
            "query_type": "shortlist_followup",
            "matched_college": f"Shortlist Colleges ({len(top_colleges)} institutes)",
            "message": "\n".join(lines),
            "evidence": "\n".join(ev_lines) if ev_lines else "Historical cutoff trend records retrieved.",
            "total_matches": len(top_colleges),
            "offer_pdf": True,
            "shortlist": shortlist
        }

    def _handle_shortlist_roi_ranking(self, question: str, parsed: Dict[str, Any]) -> Dict[str, Any]:
        """Re-ranks previous shortlist by verified ROI and cutoff competitiveness without fabricated tiers."""
        shortlist = self._conv_context.get("last_shortlist") or []
        if not shortlist:
            return {
                "status": "answered",
                "intent": "reputation_roi_ranking",
                "message": self._t("roi_no_shortlist"),
                "evidence": "No active college shortlist found in session context."
            }

        roi_rank_res = self.roi_service.rank_by_roi(shortlist) if self.roi_service else {
            "computable_count": 0,
            "not_computable_count": len(shortlist),
            "ranked_colleges": [],
            "unranked_colleges": shortlist,
            "total_count": len(shortlist),
        }

        computable_colleges = roi_rank_res.get("ranked_colleges", [])
        unranked_colleges = roi_rank_res.get("unranked_colleges", [])

        if computable_colleges:
            ranked = computable_colleges + unranked_colleges
            heading = self._t("roi_heading")
            subheading = self._t("roi_sub")
            evidence_note = "Ranked by verifiable package-to-tuition ratios with source provenance."
        else:
            ranked = sorted(
                shortlist,
                key=lambda x: (x.get("cutoff_percentile") is not None, x.get("cutoff_percentile") or -1.0),
                reverse=True
            )
            heading = self._t("roi_heading_none")
            subheading = self._t("roi_sub_none")
            evidence_note = "Audited fees/placements and popularity data unavailable in CET Cell cutoff datasets; sorted by closing cutoff competitiveness with arbitrary tiers withheld."

        self._conv_context["last_shortlist"] = ranked

        lines = [heading, subheading, ""]
        for idx, c in enumerate(ranked, 1):
            if c.get("popularity_score") is not None:
                pop_text = f"**{c['popularity_score']}/100**"
            else:
                pop_text = self._t("roi_pop_none")

            roi_display = c.get("roi_tier") or "Not Computable (Data unavailable)"
            if self._lng != "en":
                roi_display = _i18n().localize_roi(roi_display, self._lng)
            pred_desc = f"~{c['predicted_cutoff']:.2f}%" if c.get('predicted_cutoff') is not None else self._t("unavailable")
            lines.append(self._t(
                "roi_item", idx=idx, name=c['institute_name'], code=c['institute_code'], pop=pop_text, roi=roi_display,
                auto=self._term(c.get('autonomy_type', 'Unspecified')), cut=f"{c['cutoff_percentile']:.2f}",
                rank=f"{c['closing_rank']:,}", pred=pred_desc))

        lines.append(self._t("roi_pdf_updated"))

        return {
            "status": "answered",
            "intent": "reputation_roi_ranking",
            "query_type": "shortlist_followup",
            "matched_college": "Shortlist Re-ranked by ROI & Competitiveness",
            "message": "\n".join(lines),
            "evidence": evidence_note,
            "total_matches": len(ranked),
            "offer_pdf": True,
            "shortlist": ranked
        }

    def _handle_shortlist_placements(self, question: str, parsed: Dict[str, Any]) -> Dict[str, Any]:
        """Provides verified placement details for colleges in the current shortlist using ChromaDB vectors."""
        shortlist = self._conv_context.get("last_shortlist") or []
        if not shortlist:
            return {
                "status": "answered",
                "intent": "placement_details",
                "message": self._t("plc_no_shortlist"),
                "evidence": "No active college shortlist found in session context."
            }

        lines = [
            self._t("plc_title"),
            self._t("plc_intro"),
            ""
        ]
        ev_lines = []
        for idx, c in enumerate(shortlist[:5], 1):
            name = c["institute_name"]
            code = c["institute_code"]
            lines.append(self._t("cut_college", idx=idx, name=name, code=code))
            lines.append(self._t("plc_branch_status", branch=c['branch'], auto=self._term(c['autonomy_type'])))

            # Retrieve from ChromaDB vectors
            if self.college_info_agent:
                hits = self.college_info_agent.search(f"{name} placement package median company", institute_code=code, n_results=2)
                if not hits:
                    hits = self.college_info_agent.search(f"{name} engineering", institute_code=code, n_results=1)
                if hits:
                    snippet = hits[0].get("document", "").strip()
                    summary = snippet[:280] + ("..." if len(snippet) > 280 else "")
                    lines.append(self._t("plc_insight", summary=summary))
                    ev_lines.append(f"[{hits[0].get('metadata', {}).get('record_id', 'PROFILE')}] {name}: {summary}")
                else:
                    lines.append(self._t("plc_records_generic"))
            else:
                lines.append(self._t("plc_records_cell"))
            lines.append("")

        return {
            "status": "answered",
            "intent": "placement_details",
            "query_type": "shortlist_followup",
            "matched_college": "Shortlist Placement Insights",
            "message": "\n".join(lines),
            "evidence": "\n\n".join(ev_lines) if ev_lines else "Placement profiles retrieved from ChromaDB vector collection.",
            "total_matches": len(shortlist[:5]),
            "offer_pdf": True,
            "shortlist": shortlist
        }

    _FOLLOWUP_RE = re.compile(r"\b(its|this college|that college|the college)\b", re.I)

    def _expand_follow_up(self, question: str, session_id: str, institute_hint: Optional[str]) -> str:
        """Turn a short follow-up ("what about round 2?") into a full question about the same college.

        Only when the message names no college itself, the last answer in this session was a cutoff or
        trend answer, and the message changes something (round, year, category or branch). Everything it
        does not change is taken from that last answer, so nothing is guessed.
        """
        store = self.__dict__.setdefault("_last_slots", {})
        prev = store.get(session_id)
        if not prev or institute_hint or len(question) > 80 or not self._looks_like_follow_up(question):
            if prev and not institute_hint:
                store.pop(session_id, None)  # a new topic: an old college must not leak into later turns
            return question
        er = getattr(self, "entity_resolver", None)
        if er is not None and er.resolve(question).status != "not_found":
            return question
        rnd, year, cat = self.extract_round(question), self.extract_academic_year(question), self.extract_category(question)
        branch = self._requested_branch_in_query(question)
        if not branch:
            branch = next((" ".join(w.title() for w in needed) for pat, needed in BRANCH_SHORT_FORMS
                           if re.search(pat, question)), None)
        if not any((rnd, year, cat, branch)):
            return question
        branch = branch or prev.get("branch") or ""
        cat = cat or prev.get("category") or ""
        if prev.get("intent") == "trend" and not year:
            return f"How has the {cat} cutoff for {branch} at {prev['name']} changed over the years?".replace("  ", " ")
        year = year or prev.get("year") or ""
        rnd = rnd or prev.get("round")
        parts = [prev["name"], branch, cat, "cutoff", year, f"round {rnd}" if rnd else ""]
        return " ".join(p for p in parts if p)

    def _looks_like_follow_up(self, question: str) -> bool:
        """Only the changed detail plus glue words ("what about round 2?", "फेरी 2 चे काय?", "and NT1")."""
        q = question.lower()
        q = re.sub(r"\bround\s*(?:i{1,3}|iv|[1-4])\b|\b20[0-9]{2}-[0-9]{2}\b", " ", q)
        q = re.sub(r"\b[gl]?(?:open|sc|st|obc|nt1|nt2|nt3|vj|sbc|sebc)[sho]?\b|\btfws\b|\bews\b", " ", q)
        for disc in sorted(KNOWN_DISCIPLINES, key=len, reverse=True):
            q = re.sub(rf"\b{re.escape(disc)}\b", " ", q)
        q = re.sub(r"\b(?:entc|it|cse|cs|comp|mech|aids|aiml)\b", " ", q)
        words = [w.strip("?.,!;:'\"()।") for w in q.split()]
        words = [w for w in words if w and not w.isdigit()]
        return all(w in FOLLOW_UP_GLUE for w in words)

    def _remember_slots(self, session_id: str, **slots: Any) -> None:
        store = self.__dict__.setdefault("_last_slots", {})
        if len(store) > 5000:
            store.clear()
        store[session_id] = slots

    def _record_id_for(self, name: Optional[str]) -> Optional[str]:
        entry = self.resolver._name_index.get(name or "") or {}
        return entry.get("record_id")

    def _entity_resolve(self, question: str, institute_hint: Optional[str], session_id: str):
        """Run the layered resolver; fall back to the pinned college for pronoun follow-ups. Never guesses."""
        er = getattr(self, "entity_resolver", None)
        if er is None:
            return None
        res = er.resolve(institute_hint) if institute_hint else None
        if res is None or res.status == "not_found":
            res = er.resolve(question)
        if res.status == "not_found" and self._FOLLOWUP_RE.search(question or ""):
            pinned = self._active_institute.get(session_id)
            if pinned:
                from dataclasses import replace
                return replace(res, status="resolved", institute_code=pinned[0], institute_name=pinned[1],
                               confidence=0.9, layer="conversation_context")
        return res

    def _route(self, question: str):
        from types import SimpleNamespace
        try:
            try:
                from scripts.agents.query_router import route
            except ImportError:
                from query_router import route  # type: ignore
            return route(question)
        except Exception:
            return SimpleNamespace(intent="general", confidence=0.0, matched=[])

    @property
    def _guidance(self):
        if not hasattr(self, "_guidance_obj"):
            try:
                try:
                    from scripts.agents.query_router import AdmissionGuidance
                except ImportError:
                    from query_router import AdmissionGuidance  # type: ignore
                self._guidance_obj = AdmissionGuidance()
            except Exception:
                self._guidance_obj = None
        return self._guidance_obj

    def _grounded_answer(self, intent: str, question: str, name: Optional[str], code: Optional[str],
                         student_context: Optional[Dict[str, Any]], parsed: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Deterministic answers from verified stores. Missing facts are stated as unavailable, never invented."""
        base = {"matched_college": name, "institute_code": code, "intent": intent, "query_type": "single_college"}
        if intent == "placement" and code:
            try:
                try:
                    from scripts.college_metrics_service import CollegeMetricsService
                except ImportError:
                    from college_metrics_service import CollegeMetricsService  # type: ignore
                m = CollegeMetricsService.get_instance().get_metrics_for_code(code) or {}
            except Exception:
                m = {}
            pd = m.get("placement_data") or {}
            if not any(pd.get(k) is not None for k in ("median_package", "average_package", "highest_package", "placement_percentage")):
                msg = self._t("plc_unavailable", name=name)
                return {**base, "status": "unavailable", "message": msg, "answer": msg, "sources": []}
            parts = []
            if pd.get("median_package"):
                parts.append(self._t("plc_median", v=f"{pd['median_package'] / 100000:.1f}"))
            if pd.get("highest_package"):
                parts.append(self._t("plc_highest", v=f"{pd['highest_package'] / 100000:.1f}"))
            if pd.get("placement_percentage") is not None:
                parts.append(self._t("plc_placed", v=f"{pd['placement_percentage']:g}"))
            src = pd.get("source_citation") or self._t("plc_src_none")
            yr = pd.get("placement_year") or self._t("plc_year_none")
            msg = self._t("plc_msg", name=name, parts=", ".join(parts), year=yr, src=src,
                          ver=self._term(pd.get('verification_status', 'unknown')))
            if pd.get("top_recruiters"):
                msg += self._t("plc_recruiters", names=", ".join(pd["top_recruiters"][:6]))
            return {**base, "status": "answered", "message": msg, "answer": msg,
                    "sources": [{"source": src, "year": yr}]}
        if intent == "admission_chance" and code:
            return self._admission_chance_answer(base, question, name, code, student_context, parsed)
        return None

    def _admission_chance_answer(self, base, question, name, code, student_context, parsed):
        ctx = student_context or {}
        pct = parsed.get("percentile") if parsed else None
        if pct is None:
            pct = ctx.get("percentile") or ctx.get("percentage")
        m = re.search(r"(\d{2,3}(?:\.\d+)?)\s*(?:%|percentile|pct|%ile)", question, re.I)
        if m:
            pct = float(m.group(1))
        if pct is None:
            msg = self._t("chance_ask", name=name)
            return {**base, "status": "needs_clarification", "message": msg, "candidates": []}
        category = self.extract_category(question) or ctx.get("category") or "GOPENS"
        branch = self.extract_branch(question, code) or self._requested_branch_in_query(question) or "Computer Engineering"
        try:
            try:
                from scripts.cutoff_forecaster import get_forecaster
            except ImportError:
                from cutoff_forecaster import get_forecaster  # type: ignore
            fc = get_forecaster()
            pred = fc.predict(code, branch, category)
            cls = fc.classify(float(pct), pred)
        except Exception:
            msg = self._t("chance_model_down")
            return {**base, "status": "unavailable", "message": msg, "answer": msg, "sources": []}
        if cls["tier"] == "unavailable":
            reason = pred.get('reason')
            if self._lng != "en":
                reason = _i18n().localize_reason(reason, self._lng) or reason
            msg = self._t("chance_unavailable", branch=branch, name=name, cat=category, reason=reason)
        else:
            tier_disp, period, label = cls['tier'].title(), pred['training_period'], pred['label']
            if self._lng != "en":
                tier_disp = self._t(f"tier_{cls['tier']}")
                period = str(period).replace(" to ", " ते " if self._lng == "mr" else " से ")
                label = self._t("forecast_label") if label == _i18n().t("forecast_label") else label
            msg = self._t("chance_result", branch=branch, name=name, cat=category, cycle=pred['target_cycle'],
                          pred=f"{pred['predicted_cutoff']:.2f}", pct=f"{float(pct):.2f}", diff=f"{cls['difference']:+.2f}",
                          tier=tier_disp, ver=pred['model_version'], period=period, label=label)
        return {**base, "status": "answered", "message": msg, "answer": msg,
                "sources": [{"source": "Admiro cutoff forecaster", "model_version": pred.get("model_version")}]}

    def answer(
        self,
        question: str,
        institute_hint: Optional[str] = None,
        student_context: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        feasibility_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Process student question through resolution, retrieval, and structured formatting."""
        q_lower = question.lower()

        lang = str((student_context or {}).get("response_language") or "en").lower()
        self._lang = lang if lang in ("mr", "hi") else "en"
        # Never fall back to the previous caller's session: that would carry one user's context into another's answer.
        active_sid = session_id or (student_context.get("session_id") if student_context else None) or "default_session"
        active_uid = user_id or (student_context.get("user_id") if student_context else None)
        if active_sid != getattr(self, "_current_session_id", None):
            self._conv_context = {}
        self._current_session_id = active_sid
        question = self._expand_follow_up(question, active_sid, institute_hint)
        q_lower = question.lower()

        session_state = None
        if getattr(self, "memory_store", None) is not None:
            session_state = self.memory_store.get_or_create_session(active_sid, user_id=active_uid)
            self._conv_context = session_state.to_legacy_context()

        # Step 0a: deterministic routing for single-college facts that must come from verified stores / the model.
        routed = self._route(question)
        early_ent = self._entity_resolve(question, institute_hint, active_sid)
        if routed.intent in ("placement", "admission_chance") and early_ent is not None and early_ent.status == "resolved":
            early_parsed: Dict[str, Any] = {}
            if self.query_parser is not None:
                try:
                    early_parsed = self.query_parser.parse_query(question, conversation_context=self._conv_context)
                except Exception:
                    early_parsed = {}
            g = self._grounded_answer(routed.intent, question, early_ent.institute_name, early_ent.institute_code,
                                      student_context, early_parsed)
            if g is not None:
                self._active_institute[active_sid] = (early_ent.institute_code, early_ent.institute_name or "")
                return g

        # Step 0: Robust Intent & Entity Parsing (Qwen / Rule-based)
        parsed = {}
        if self.query_parser is not None:
            try:
                parsed = self.query_parser.parse_query(question, conversation_context=self._conv_context)
            except Exception:
                parsed = {}
        if feasibility_filter is not None:
            parsed["feasibility_filter"] = feasibility_filter

        # Profile Update Handling (e.g. Change my percentile to 95)
        if session_state is not None:
            if parsed.get("percentile") is not None and any(w in q_lower for w in ["change my percentile", "update my percentile", "percentile to"]):
                session_state.profile.update_field("percentile", parsed["percentile"])
                self.memory_store.save_session(session_state)
                self._conv_context = session_state.to_legacy_context()
            if parsed.get("requested_unique_colleges") is not None and parsed.get("is_follow_up"):
                session_state.profile.update_field("requested_unique_colleges", parsed["requested_unique_colleges"])
                self.memory_store.save_session(session_state)
                self._conv_context = session_state.to_legacy_context()

        # Handle Conversational Follow-Up queries against previous shortlist
        if parsed.get("is_follow_up") and self._conv_context.get("last_shortlist"):
            f_intent = parsed.get("intent")
            if f_intent == "cutoff_analysis":
                return self._handle_shortlist_cutoff_analysis(question, parsed)
            elif f_intent == "reputation_roi_ranking":
                return self._handle_shortlist_roi_ranking(question, parsed)
            elif f_intent == "placement_details":
                return self._handle_shortlist_placements(question, parsed)

        # Handle explicit cross-college numerical queries (e.g. between X and Y percentile, closing rank above Z)
        if any(k in q_lower for k in ["between ", "closing rank above", "closing rank below", "closing rank >", "closing rank <"]):
            cross_res = self._handle_cross_college_query(question)
            if cross_res is not None:
                return cross_res

        # Handle Multi-College Discovery Queries
        if (parsed.get("is_multi_college") or parsed.get("intent") == "multi_college_discovery") and not institute_hint:
            return self._handle_multi_college_discovery(question, parsed, student_context=student_context)
        is_multi_college_query = (
            q_lower.startswith(("list colleges", "which colleges", "compare colleges", "give me a shortlist", "show me every college", "rank colleges"))
            or ("top " in q_lower and "colleges" in q_lower)
            or ("shortlist" in q_lower)
            or ("between " in q_lower and "percentile" in q_lower)
        )

        if student_context and (
            is_multi_college_query or 
            PERSONAL_QUERY_RE.search(q_lower)
        ):
            pers_res = self._handle_personalized_student_query(question, student_context)
            if pers_res is not None:
                return pers_res

        if is_multi_college_query and not institute_hint:
            cross_res = self._handle_cross_college_query(question)
            if cross_res is not None:
                return cross_res

        if routed.intent == "admission_guidance" and self.entity_resolver is not None \
                and self.entity_resolver.resolve(question).status == "not_found":
            g = self._guidance.lookup(question, lang=self._lng) if self._guidance else None
            if g:
                return {"status": "answered", "intent": "admission_guidance", "query_type": "guidance",
                        "answer": g["answer"], "message": g["answer"],
                        "sources": [{"source": g["source"], "url": g["source_url"], "reviewed": g["last_reviewed"]}]}

        resolution: CollegeResolution
        ent = self._entity_resolve(question, institute_hint, active_sid)
        if ent is not None and ent.status == "needs_clarification":
            return {
                "status": "needs_clarification",
                "message": ent.question if self._lng == "en" else self._t(
                    "clarify_candidates", cands="; ".join(c.get("label") or c.get("institute_name") or "" for c in ent.candidates)),
                "candidates": [c.get("institute_name") for c in ent.candidates],
                "candidate_codes": [c.get("institute_code") for c in ent.candidates],
                "confidence": ent.confidence,
                "resolution_layer": ent.layer,
            }
        if ent is not None and ent.status == "resolved":
            resolution = CollegeResolution(
                matched=True, status="resolved", institute_name=ent.institute_name,
                institute_code=ent.institute_code, record_id=self._record_id_for(ent.institute_name),
                confidence=ent.confidence, match_type=ent.layer,
            )
        elif institute_hint:
            resolution = self.resolver.resolve(institute_hint)
            if not resolution.matched and resolution.status != "needs_clarification":
                resolution = self.resolver.resolve(question)
        else:
            resolution = self.resolver.resolve(question)
        if resolution.matched and resolution.institute_code:
            if len(self._active_institute) > 5000:
                self._active_institute.clear()
            self._active_institute[active_sid] = (resolution.institute_code, resolution.institute_name or "")

        # Handle ambiguous match requiring clarification
        if resolution.status == "needs_clarification":
            candidates_list = [
                c.institute_name if hasattr(c, "institute_name") else str(c)
                for c in resolution.candidates
            ]
            msg = resolution.message
            if self._lng != "en":
                msg = self._t("clarify_candidates", cands="; ".join(candidates_list)) if candidates_list else self._t("no_college_match")
            return {
                "status": "needs_clarification",
                "message": msg,
                "candidates": candidates_list,
            }

        if not resolution.matched:
            cross_res = self._handle_cross_college_query(question)
            if cross_res is not None:
                return cross_res
            return {
                "status": "needs_clarification",
                "message": self._t("no_college_match"),
                "candidates": [],
            }

        matched_name = resolution.institute_name
        code = resolution.institute_code

        record_id = resolution.record_id

        grounded = self._grounded_answer(routed.intent, question, matched_name, code, student_context, parsed)
        if grounded is not None:
            return grounded

        intent = self.classify_intent(question)
        evidence_blocks: List[str] = []
        payload_extras: Dict[str, Any] = {}

        # 1. Process cutoff branch
        if intent in ("cutoff", "both"):
            if self.cutoff_agent is None:
                evidence_blocks.append("CUTOFF EVIDENCE:\n" + CUTOFF_UNAVAILABLE)
            elif not code:
                evidence_blocks.append(
                    "CUTOFF EVIDENCE:\nNo institute_code is stored for this college, "
                    "so cutoff records cannot be looked up. No cutoff values were generated."
                )
            else:
                category = self.extract_category(question)
                round_no = self.extract_round(question)
                branch = self.extract_branch(question, code)
                year = self.extract_academic_year(question)
                requested_branch = self._requested_branch_in_query(question)

                if requested_branch and not branch:
                    # Explicit branch asked for, but not offered at this college
                    if intent == "cutoff":
                        return {
                            "status": "unavailable",
                            "matched_college": matched_name,
                            "institute_code": code,
                            "record_id": record_id,
                            "intent": intent,
                            "message": self._t("branch_not_offered", branch=requested_branch, name=matched_name, code=code),
                            "evidence": "CUTOFF EVIDENCE:\nRequested branch is not offered at this institute.",
                        }
                    else:
                        evidence_blocks.append(
                            f"CUTOFF EVIDENCE:\nThe requested branch '{requested_branch}' is not offered by {matched_name}."
                        )
                else:
                    results = self.cutoff_agent.get_cutoffs(
                        code, year=year, branch_query=branch, category=category, round_no=round_no
                    )
                    self._remember_slots(active_sid, intent="cutoff", name=matched_name, branch=branch,
                                         category=category, round=round_no, year=year)
                    if results and not category:
                        # No category in the question: the student's own category and the newest year first,
                        # so a short answer shows the rows that matter to them (not defence/minority quotas).
                        results = _rank_cutoff_records(results, (student_context or {}).get("category"))[:MAX_CUTOFF_ROWS]
                    if not results:
                        if intent == "cutoff":
                            return {
                                "status": "unavailable",
                                "matched_college": matched_name,
                                "institute_code": code,
                                "record_id": record_id,
                                "intent": intent,
                                "message": self._t(
                                    "no_cutoff_for_college", name=matched_name, branch=branch or self._t("unspecified"),
                                    cat=category or self._t("unspecified"), rnd=round_no or self._t("unspecified"),
                                    year=year or self._t("unspecified")),
                                "evidence": "CUTOFF EVIDENCE:\nNo matching cutoff records found.",
                            }
                        else:
                            evidence_blocks.append("CUTOFF EVIDENCE:\nNo matching cutoff records found.")
                    else:
                        evidence_blocks.append("CUTOFF EVIDENCE:\n" + self.cutoff_agent.as_evidence_text(results))

        # 2. Process historical cutoff trend branch
        elif intent == "trend":
            if self.cutoff_agent is None:
                evidence_blocks.append("CUTOFF EVIDENCE:\n" + CUTOFF_UNAVAILABLE)
            elif not code:
                evidence_blocks.append(
                    "CUTOFF EVIDENCE:\nNo institute_code is stored for this college, "
                    "so cutoff trend records cannot be looked up. No cutoff values were generated."
                )
            else:
                category = self.extract_category(question) or "GOPENS"
                round_no = self.extract_round(question) or 1
                branch = self.extract_branch(question, code)
                requested_branch = self._requested_branch_in_query(question)

                if requested_branch and not branch:
                    return {
                        "status": "unavailable",
                        "matched_college": matched_name,
                        "institute_code": code,
                        "record_id": record_id,
                        "intent": "trend",
                        "message": self._t("branch_not_offered", branch=requested_branch, name=matched_name, code=code),
                        "evidence": "CUTOFF TREND EVIDENCE:\nRequested branch is not offered at this institute.",
                    }

                if not branch:
                    avail_branches = self.cutoff_agent.list_branches(code)
                    if avail_branches:
                        branch = avail_branches[0]

                if not branch or not self.cutoff_analyzer:
                    return {
                        "status": "unavailable",
                        "matched_college": matched_name,
                        "institute_code": code,
                        "record_id": record_id,
                        "intent": "trend",
                        "message": self._t("trend_unavailable", name=matched_name),
                        "evidence": "CUTOFF TREND EVIDENCE:\nTrend analysis unavailable.",
                    }

                self._remember_slots(active_sid, intent="trend", name=matched_name, branch=branch,
                                     category=self.extract_category(question), round=None, year=None)
                trend_res = self.cutoff_analyzer.compare_across_years(
                    code, branch=branch, category=category, round_no=round_no
                )
                payload_extras["trend_analysis"] = trend_res
                if trend_res.get("status") != "available":
                    return {
                        "status": "unavailable",
                        "matched_college": matched_name,
                        "institute_code": code,
                        "record_id": record_id,
                        "intent": "trend",
                        "trend_analysis": trend_res,
                        "message": (trend_res.get("message", "Historical cutoff trend data is unavailable for this query.")
                                    if self._lng == "en" else self._t("trend_unavailable", name=matched_name)),
                        "evidence": "CUTOFF TREND EVIDENCE:\n" + trend_res.get("message", "No trend data available."),
                    }

                raw_records = self.cutoff_agent.get_cutoffs(
                    code, branch_query=branch, category=category, round_no=round_no
                )
                ev_by_year = {r["academic_year"]: r.get("evidence_id") for r in raw_records if r.get("evidence_id")}

                lines = [
                    f"HISTORICAL CUTOFF TREND ({trend_res.get('institute_name')} - {branch} - {category}, Round {round_no}):"
                ]
                for yr in trend_res.get("years_tracked", []):
                    r = trend_res.get("rank_history", {}).get(yr)
                    p = trend_res.get("percentile_history", {}).get(yr)
                    ev_tag = f"[{ev_by_year[yr]}]" if yr in ev_by_year else ""
                    lines.append(f"  {ev_tag} {yr}: Closing Rank = {r}, Closing Percentile = {p}".strip())
                for pair, d_r in trend_res.get("rank_deltas", {}).items():
                    d_p = trend_res.get("percentile_deltas", {}).get(pair, 0.0)
                    lines.append(f"  Shift ({pair}): Rank Delta = {d_r:+d}, Percentile Delta = {d_p:+.4f}")
                lines.append(trend_res.get("disclaimer", ""))
                evidence_blocks.append("CUTOFF TREND EVIDENCE:\n" + "\n".join(lines))

                if raw_records:
                    evidence_blocks.append(
                        "RAW EVIDENCE RECORDS:\n" + self.cutoff_agent.as_evidence_text(raw_records)
                    )

        # 3. Process college info branch
        if intent in ("info", "both"):
            if self.college_info_agent:
                results = self.college_info_agent.search(
                    question, institute_code=code, record_id=record_id
                )
                evidence_blocks.append(
                    "COLLEGE INFO EVIDENCE:\n" + self.college_info_agent.as_evidence_text(results)
                )
            elif intent == "info":
                # Operators see how to fix it in the logs; students only see a plain sentence.
                _log.warning("College-information index is not available; build it with scripts/build_vector_index.py")
                evidence_blocks.append(
                    "COLLEGE INFO EVIDENCE:\nDetailed college profile information is not available right now."
                )

        # Early return for pure cutoff or trend question when cutoff agent is missing
        if intent in ("cutoff", "trend", "option_plan") and self.cutoff_agent is None:
            return {
                "status": "unavailable",
                "matched_college": matched_name,
                "institute_code": code,
                "record_id": record_id,
                "intent": intent,
                "message": self._t("cutoff_unavailable"),
                "evidence": "\n\n".join(evidence_blocks) if evidence_blocks else "CUTOFF EVIDENCE:\n" + CUTOFF_UNAVAILABLE,
            }

        evidence = "\n\n".join(evidence_blocks) if evidence_blocks else "No evidence retrieved."

        payload: Dict[str, Any] = {
            "matched_college": matched_name,
            "institute_code": code,
            "record_id": record_id,
            "intent": intent,
            "evidence": evidence,
            **payload_extras,
        }

        # Evidence-only mode (Phase 1 default)
        if not self.llm_call:
            payload["status"] = "evidence_only"
            if student_context:
                name = student_context.get("name") or "Student"
                raw_cat = str(student_context.get("category") or "not set in profile").strip()
                pct = student_context.get("percentage") or student_context.get("percentile")
                pct_str = f"{float(pct):.1f}%" if pct else "Declared"
                pers_note = (
                    f"\n\n--- Personalized Admission Context for {name} ---\n"
                    f"Candidate Category: {raw_cat} | Academic Score: {pct_str}\n"
                    f"Recommendation: Review this institute's category cutoff against your option form priority."
                )
                payload["personalized_note"] = pers_note
                payload["evidence"] = evidence + pers_note
            return payload

        # LLM inference mode (Phase 2+)
        # A PDF the student uploaded is extra (untrusted) evidence with its own [Uploaded PDF: ...] tags,
        # so the model can ground on it and the output guard accepts its figures.
        doc_evidence = (student_context or {}).get("uploaded_document_evidence")
        if doc_evidence:
            evidence = f"{evidence}\n\nUPLOADED PDF EVIDENCE:\n{doc_evidence}"
            payload["evidence"] = evidence
        language_rule = ""
        lang = (student_context or {}).get("response_language")
        if lang in ("mr", "hi"):
            lang_name = "Marathi (मराठी)" if lang == "mr" else "Hindi (हिंदी)"
            language_rule = (
                f"\n7. Write the whole answer in simple, student-friendly {lang_name}. Keep college names, institute "
                "codes, 9-digit DTE choice codes, branch names and citation tags exactly as written in the evidence "
                "(in English). Write all numbers with digits 0-9."
            )
        system = (
            "You are an admission decision-support assistant for Maharashtra engineering admissions (MHT-CET CAP).\n"
            "Follow these strict rules:\n"
            "1. Answer ONLY using the facts present in the EVIDENCE section (inside <evidence>).\n"
            "2. Every factual statement must cite its exact source using the EXACT bracketed identifier tag supplied at the beginning of each evidence item "
            "(for example, copy verbatim the tag from evidence like [EV-01002-COMP-GOPENS-R1] or [2020-21:01002:100224210:na:GOPENS:R1:S1]). "
            "Never invent, shorten, modify, or rewrite citation identifiers. "
            "Never replace the identifier or prefix it with placeholder words like 'record_id:'. "
            "Preserve the complete bracketed format exactly as provided in the evidence.\n"
            "3. If specific information (e.g. fees, placements, accreditation, cutoff) is not explicitly present in the evidence, "
            "state clearly that it is not available in the college records instead of guessing.\n"
            "4. NEVER invent, extrapolate, or approximate admission cutoffs, ranks, percentiles, or seat allocations.\n"
            "5. If the evidence states that cutoff data is unavailable, report that cutoffs are unavailable.\n"
            "6. Never guarantee or promise admission.\n"
            "How to write the answer (students and parents read it on a phone):\n"
            "- Start with a one- or two-sentence direct answer to the question, with the key number if there is one.\n"
            "- Then use at most 3 short sections with clear headings, and at most 5 bullet points per section.\n"
            "- One idea per bullet, in plain everyday words. Explain any term a 17-year-old may not know "
            "(e.g. 'GOPENS = general seat, Open category').\n"
            "- Show the student's own category first when the evidence has several categories.\n"
            "- Do not repeat the same fact, do not paste raw evidence rows, and keep the citation tag at the end of the line.\n"
            "- End with one line starting 'Next step:' that tells the student what to do now."
            + language_rule
            + _guardrails().SYSTEM_PROMPT_GUARD
        )
        user = _guardrails().build_guarded_user_prompt(
            evidence, question,
            "Instructions: Answer the student question using only facts from the evidence above. "
            "For every fact, include the exact bracketed citation tag copied verbatim from the evidence. "
            "Do not alter or rewrite citation tags.",
        )

        try:
            raw_answer = self.llm_call(system, user)
            payload["status"] = "answered"
            payload["answer"] = normalize_citations(raw_answer, evidence, intent=intent)
            payload["answer_source"] = "llm"  # lets the chat service apply output grounding checks
        except Exception as exc:
            _log.warning("LLM generation failed: %s", exc)
            payload["status"] = "llm_error"
            payload["error"] = str(exc)  # internal only; never returned to clients
            # Internal details (hosts, model names) stay in the logs, never in the user-facing message.
            payload["message"] = self._t("llm_error_msg")
        return payload

    def evaluate_student(
        self,
        student: StudentProfile,
        college_university: Optional[str] = None,
        is_autonomous_or_state_level: bool = False,
    ) -> EligibilityResult:
        """Evaluate candidate student profile using deterministic CAP rules."""
        if self.rules_engine is None:
            raise RuntimeError("AdmissionRulesEngine is not available.")
        return self.rules_engine.evaluate_student(
            student,
            target_college_university=college_university,
            is_autonomous_or_state_level=is_autonomous_or_state_level,
        )

    def compare_colleges(
        self,
        institute_queries: List[str],
        branch: str,
        category: str,
        academic_year: str = "2024-25",
        round_no: int = 1,
    ) -> Dict[str, Any]:
        """Compare multiple institutes side-by-side for a specific branch and category."""
        if self.recommendation_engine is None:
            return {"status": "unavailable", "message": CUTOFF_UNAVAILABLE}
        codes = []
        for q in institute_queries:
            res = self.resolver.resolve(q)
            if res.matched and res.institute_code:
                codes.append(res.institute_code)
            else:
                codes.append(q)
        return self.recommendation_engine.compare_colleges(
            codes, branch=branch, category=category, academic_year=academic_year, round_no=round_no
        )

    def analyze_trend(
        self,
        institute_query: str,
        branch: str,
        category: str,
        round_no: int = 1,
    ) -> Dict[str, Any]:
        """Analyze multi-year cutoff trend for an institute, branch, and category."""
        if self.cutoff_analyzer is None:
            return {"status": "unavailable", "message": CUTOFF_UNAVAILABLE}
        res = self.resolver.resolve(institute_query)
        if not res.matched or not res.institute_code:
            return {
                "status": "needs_clarification",
                "message": f"Could not resolve institute '{institute_query}'.",
            }
        return self.cutoff_analyzer.compare_across_years(
            res.institute_code, branch=branch, category=category, round_no=round_no
        )

    def compare_rounds(
        self,
        institute_query: str,
        branch: str,
        category: str,
        year: str,
        list_type: str = "CAP",
    ) -> Dict[str, Any]:
        """Track progression across CAP rounds for an institute."""
        if self.cutoff_analyzer is None:
            return {"status": "unavailable", "message": CUTOFF_UNAVAILABLE}
        res = self.resolver.resolve(institute_query)
        if not res.matched or not res.institute_code:
            return {
                "status": "needs_clarification",
                "message": f"Could not resolve institute '{institute_query}'.",
            }
        return self.cutoff_analyzer.compare_rounds(
            res.institute_code, branch=branch, category=category, year=year, list_type=list_type
        )

    def plan_options(
        self,
        student: StudentProfile,
        preferred_options: List[Dict[str, str]],
        academic_year: Optional[str] = None,
        round_no: int = 1,
    ) -> Dict[str, Any]:
        """Plan and structure candidate options into a strategic CAP preference form."""
        if self.option_planner is None:
            return {"status": "unavailable", "message": CUTOFF_UNAVAILABLE}
        resolved_prefs: List[Dict[str, str]] = []
        for opt in preferred_options:
            item = dict(opt)
            if not item.get("institute_code") and item.get("institute_name"):
                r = self.resolver.resolve(item["institute_name"])
                if r.matched and r.institute_code:
                    item["institute_code"] = r.institute_code
            resolved_prefs.append(item)
        return self.option_planner.build_option_plan(
            student, resolved_prefs, academic_year=academic_year, round_no=round_no
        )
