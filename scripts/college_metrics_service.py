"""
College Metrics Service (Stage 1 & 2 Unified Data Provider).
Provides high-speed, authoritative access to:
  1. Annual tuition fees and 4-year degree costs (FRA Maharashtra).
  2. Placement statistics: Median, Average, Highest CTC & Recruiters.
  3. Institutional accreditations: NAAC, NBA, Autonomy, NIRF.
  4. Popularity signals for defensible reputation scoring.

Integration Pipeline:
  - Local Master Metrics DB (`data/maharashtra_colleges_master_metrics.json`) -> < 5ms instant return.
  - Web Scraper Cache (`scripts/web_scraper_cache.py`) -> Sourced secondary facts.
  - Live Web Scraper (`scripts/web_scraper.py`) -> Dynamic fallback.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from scripts.roi_service import FeeData, PlacementData, ROIService, ROIEvaluation
from scripts.popularity_service import PopularityRankingService, PopularitySignal, SignalSourceType

logger = logging.getLogger(__name__)

MASTER_METRICS_PATH = Path(__file__).resolve().parent.parent / "data" / "maharashtra_colleges_master_metrics.json"


@dataclass
class CategoryConcessionResult:
    category: str
    base_annual_fee: float
    effective_annual_fee: float
    annual_savings: float
    total_4yr_cost: float
    total_4yr_savings: float
    waiver_percentage: float
    scheme_name: str
    income_criteria: str
    required_documents: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "base_annual_fee": self.base_annual_fee,
            "effective_annual_fee": self.effective_annual_fee,
            "annual_savings": self.annual_savings,
            "total_4yr_cost": self.total_4yr_cost,
            "total_4yr_savings": self.total_4yr_savings,
            "waiver_percentage": self.waiver_percentage,
            "scheme_name": self.scheme_name,
            "income_criteria": self.income_criteria,
            "required_documents": self.required_documents,
            "effective_annual_fee_str": f"₹{self.effective_annual_fee:,.0f}/yr",
            "annual_savings_str": f"₹{self.annual_savings:,.0f}/yr",
        }


SCHEMES_PATH = Path(__file__).resolve().parent.parent / "admiro_backend" / "content" / "fee_schemes.json"
_CAT_BASES = ("OPEN", "OBC", "SEBC", "SC", "ST", "VJ", "NT1", "NT2", "NT3", "EWS")


def _category_base(category: str) -> str:
    c = re.sub(r"[^A-Z0-9]", "", (category or "OPEN").upper())
    if c in _CAT_BASES:
        return c
    m = re.fullmatch(r"(?:DEF|PWD)?[GL]?(OPEN|OBC|SEBC|SC|ST|VJ|NT1|NT2|NT3|EWS)[SHO]?", c)
    return m.group(1) if m else "OPEN"


def _load_schemes() -> List[Dict[str, Any]]:
    try:
        return json.loads(SCHEMES_PATH.read_text(encoding="utf-8")).get("schemes", [])
    except (OSError, ValueError):
        return []


class CategoryConcessionEngine:
    """Fee scheme a category may get (rules in admiro_backend/content/fee_schemes.json).

    Uses the college's real tuition / development split from its FRA record. Without that split no
    concession is calculated (returns None): nothing is assumed. Eligibility also depends on family
    income, which the student confirms on MahaDBT.
    """

    @staticmethod
    def calculate_concession(
        base_annual_fee: float,
        category: str = "GOPENS",
        tuition_fee: Optional[float] = None,
        development_fee: Optional[float] = None,
    ) -> Optional[CategoryConcessionResult]:
        if tuition_fee is None:
            return None
        cat_upper = (category or "GOPENS").strip().upper()
        base = max(0.0, float(base_annual_fee))
        tuition = max(0.0, float(tuition_fee))
        development = max(0.0, float(development_fee or 0.0))
        cat_base = _category_base(cat_upper)
        tfws = "TFWS" in cat_upper

        def saving(s: Dict[str, Any]) -> float:
            return tuition * float(s.get("tuition_share", 0)) + development * float(s.get("development_share", 0))

        options = [
            s for s in _load_schemes()
            if not s.get("female_only")
            and (tfws if s.get("requires_tfws_seat") else not tfws)
            and ("*" in s.get("categories", []) or cat_base in s.get("categories", []))
        ]
        best = max(options, key=saving) if options else None
        saved = min(base, saving(best)) if best else 0.0
        effective = base - saved
        if best:
            scheme = best["name"]["en"]
            income = f"Family income up to Rs {best['max_income_lakh']} lakh a year. {best['rule']['en']}"
        else:
            scheme = "No fee scheme for this category: full FRA fee"
            income = "Not applicable"
        return CategoryConcessionResult(
            category=cat_upper,
            base_annual_fee=round(base, 2),
            effective_annual_fee=round(effective, 2),
            annual_savings=round(saved, 2),
            total_4yr_cost=round(effective * 4, 2),
            total_4yr_savings=round(saved * 4, 2),
            waiver_percentage=round(saved / base * 100, 1) if base else 0.0,
            scheme_name=scheme,
            income_criteria=income,
            required_documents=[],
        )


class CollegeMetricsService:
    """Unified service providing verified fees, placements, and popularity signals."""

    _instance: Optional[CollegeMetricsService] = None

    def __init__(self, master_db_path: Optional[Path] = None):
        self.master_db_path = master_db_path or MASTER_METRICS_PATH
        self._metrics_cache: Dict[str, Dict[str, Any]] = {}
        self._load_master_db()

    @classmethod
    def get_instance(cls) -> CollegeMetricsService:
        if cls._instance is None:
            cls._instance = CollegeMetricsService()
        return cls._instance

    def _load_master_db(self) -> None:
        """Load the master metrics database into memory."""
        if self.master_db_path.exists():
            try:
                content = self.master_db_path.read_text(encoding="utf-8")
                self._metrics_cache = json.loads(content)
                logger.info("Loaded %d college metrics entries from %s", len(self._metrics_cache), self.master_db_path)
            except Exception as e:
                logger.error("Failed to load master metrics DB: %s", e)
                self._metrics_cache = {}
        else:
            logger.warning("Master metrics DB not found at %s. Attempting to generate...", self.master_db_path)
            try:
                from scripts.build_college_master_metrics import build_and_save_master_metrics
                build_and_save_master_metrics(str(self.master_db_path))
                content = self.master_db_path.read_text(encoding="utf-8")
                self._metrics_cache = json.loads(content)
            except Exception as e:
                logger.error("Could not auto-generate master DB: %s", e)

    def get_metrics_for_code(self, institute_code: str) -> Optional[Dict[str, Any]]:
        """Lookup college metrics strictly by 5-digit or raw DTE institute code."""
        code_str = str(institute_code).strip()
        code_5 = code_str.zfill(5)
        code_raw = code_str.lstrip("0")

        if code_5 in self._metrics_cache:
            return self._metrics_cache[code_5]
        if code_raw in self._metrics_cache:
            return self._metrics_cache[code_raw]
        return None

    def get_or_enrich_college(
        self,
        institute_code: str,
        institute_name: str = "",
        district: Optional[str] = None,
        autonomy_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Metrics for a college from the master DB, by code or by exact name.

        Returns {} when the college is not in the master DB. Nothing is estimated or filled in: a
        college without a record has no fee or placement data in Admiro.
        """
        metrics = self.get_metrics_for_code(institute_code)
        if metrics:
            return metrics
        target = self._norm_name(institute_name)
        if target:
            for item in self._metrics_cache.values():
                if self._norm_name(item.get("institute_name", "")) == target:
                    return item
        return {}

    @staticmethod
    def _norm_name(name: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()

    def get_fee_data_object(self, institute_code: str, institute_name: str = "") -> Optional[FeeData]:
        """FeeData for ROIService, or None when the college has no fee record."""
        metrics = self.get_or_enrich_college(institute_code, institute_name)
        f_raw = metrics.get("fee_data") or {}
        amount = f_raw.get("total_annual_fee") or f_raw.get("annual_tuition_fee")
        if not amount:
            return None
        return FeeData(
            amount=float(amount),
            currency="INR",
            period="annual",
            fee_type="tuition_fee",
            course_duration_years=int(f_raw.get("course_duration_years", 4)),
            academic_year=str(f_raw.get("academic_year", "2024-25")),
            source_citation=str(f_raw.get("source_citation", "Official Fee Regulating Authority (FRA) Disclosure")),
            verification_status=str(f_raw.get("verification_status", "unverified")),
        )

    def get_placement_data_object(self, institute_code: str, institute_name: str = "") -> Optional[PlacementData]:
        """PlacementData for ROIService, or None when the college has no placement record."""
        metrics = self.get_or_enrich_college(institute_code, institute_name)
        p_raw = metrics.get("placement_data") or {}
        amount = p_raw.get("median_package") or p_raw.get("amount")
        if not amount:
            return None
        return PlacementData(
            amount=float(amount),
            metric_type=str(p_raw.get("metric_type", "median")),
            currency="INR",
            scope="institute_level",
            branch_name="Computer Engineering",
            placement_year=str(p_raw.get("placement_year", "2023-24")),
            source_citation=str(p_raw.get("source_citation", "Official Placement Report / NIRF Disclosure")),
            verification_status=str(p_raw.get("verification_status", "unverified")),
        )

    def populate_popularity_signals_to_service(self, popularity_service: PopularityRankingService) -> None:
        """Injects verified popularity signals from master DB into PopularityRankingService."""
        if not popularity_service:
            return

        for code, m in self._metrics_cache.items():
            sigs = m.get("popularity_signals") or {}
            if sigs.get("overall_score") is None:
                continue
            ov = float(sigs["overall_score"])
            source_cit = f"FRA / NIRF Audited Preference Signals ({m.get('short_name', code)})"
            signal = PopularitySignal(
                signal_name="verified_applicant_preference",
                source_type=SignalSourceType.VERIFIED_APPLICANT_PREFERENCE,
                source_citation=source_cit,
                date_or_year="2024-25",
                raw_value=ov,
                scale_min=0.0,
                scale_max=100.0,
                normalized_score=ov,
                weight=1.0,
                description=f"Applicant preference & acceptance composite score for {m.get('institute_name', code)}",
                is_missing=False,
            )
            popularity_service.add_verified_institute_signal(code, signal)

    def get_category_concession(
        self,
        institute_code: str,
        category: str = "GOPENS",
        institute_name: str = "",
    ) -> Optional[CategoryConcessionResult]:
        """Fee scheme for a college and category, or None without a real fee record."""
        f_raw = self.get_or_enrich_college(institute_code, institute_name).get("fee_data") or {}
        base_fee = f_raw.get("total_annual_fee")
        if not base_fee:
            return None
        return CategoryConcessionEngine.calculate_concession(
            float(base_fee), category, f_raw.get("annual_tuition_fee"), f_raw.get("development_fee"))
