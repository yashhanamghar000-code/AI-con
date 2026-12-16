# -*- coding: utf-8 -*-
"""
Cutoff Service Implementation.
Wraps CutoffAgent, StructuredCollegeDiscoveryService, and CollegeMetricsService
for real college search, detail inspection, and side-by-side comparison.
"""

from typing import Dict, Any, Optional, List
from pathlib import Path
from admiro_backend.config.settings import settings


class CutoffService:
    """Provides high-performance querying over verified cutoff indices and college metrics."""

    def __init__(self, cutoff_agent=None, cutoffs_dir: Optional[Path] = None):
        self._cutoff_agent = cutoff_agent
        self._discovery_service = None
        self._metrics_service = None
        self.cutoffs_dir = cutoffs_dir or settings.CUTOFFS_PATH

    @property
    def agent(self):
        if self._cutoff_agent is None:
            try:
                from scripts.agents.cutoff_agent import CutoffAgent
                base_dir = Path(__file__).resolve().parent.parent.parent.parent
                staging_dir = base_dir / "cutoffs" / "phase3_final_staging"
                target_dir = staging_dir if staging_dir.is_dir() else self.cutoffs_dir
                self._cutoff_agent = CutoffAgent(cutoffs_dir=target_dir)
            except Exception:
                pass
        return self._cutoff_agent

    @property
    def discovery(self):
        if self._discovery_service is None and self.agent is not None:
            try:
                from scripts.college_discovery import StructuredCollegeDiscoveryService
                self._discovery_service = StructuredCollegeDiscoveryService(self.agent)
            except Exception:
                pass
        return self._discovery_service

    @property
    def metrics(self):
        if self._metrics_service is None:
            try:
                from scripts.college_metrics_service import CollegeMetricsService
                self._metrics_service = CollegeMetricsService.get_instance()
            except Exception:
                pass
        return self._metrics_service

    @property
    def forecaster(self):
        if getattr(self, "_forecaster", None) is None:
            from scripts.cutoff_forecaster import get_forecaster
            self._forecaster = get_forecaster()
        return self._forecaster

    def _attach_prediction(self, item: Dict[str, Any], percentile: Optional[float]) -> Dict[str, Any]:
        """Classify with the target-cycle MODEL PREDICTION. The historical cutoff stays as separate evidence.

        No fallback: when the model abstains the tier is "unavailable" with the reason, never a guess
        derived from some historical year.
        """
        hist_pct = item.get("closing_percentile")
        item["historical_cutoff"] = {"percentile": hist_pct, "academic_year": item.get("academic_year"),
                                     "round": item.get("round"), "source": "official CAP cutoff (historical)"}
        pred = self.forecaster.predict(item.get("institute_code", ""), item.get("branch", ""), item.get("category", ""))
        cls = self.forecaster.classify(percentile, pred)
        item["prediction"] = {k: pred.get(k) for k in ("status", "predicted_cutoff", "interval", "reason", "model_version",
                                                       "training_period", "target_cycle", "seat_level", "history", "label")}
        item["prediction"].update({"candidate_percentile": percentile, "difference": cls["difference"],
                                   "tier_reason": cls["tier_reason"]})
        item["predicted_cutoff"] = pred.get("predicted_cutoff")
        item["tier"] = cls["tier"]
        from admiro_backend.services.admission.chance import chance_band, chance_percent
        item["chance_percent"] = chance_percent(percentile, pred)
        item["chance_band"] = chance_band(item["chance_percent"])
        item["prediction"]["chance_percent"] = item["chance_percent"]
        return item

    @staticmethod
    def _compute_tier(cutoff_pct: Optional[float], percentile: Optional[float]) -> str:
        """Legacy helper retained for callers outside the Colleges section; NOT used for classification there."""
        if cutoff_pct is None or percentile is None:
            return "match"
        delta = percentile - cutoff_pct
        if delta < -2.0:
            return "reach"
        if delta <= 2.5:
            return "match"
        return "safe"

    @staticmethod
    def _normalize_category(category: Optional[str]) -> str:
        c = (category or "GOPENS").strip().upper()
        if c in ("OPEN", "GENERAL"):
            return "GOPENS"
        if c == "OBC":
            return "GOBCS"
        if c == "SC":
            return "GSCS"
        if c == "ST":
            return "GSTS"
        return c

    def _enrich_metrics(self, code: str, name: str = "", district: str = "", autonomy: str = "") -> Dict[str, Any]:
        if not self.metrics:
            return {}
        try:
            m = self.metrics.get_metrics_for_code(code)
            if not m and name:
                m = self.metrics.get_or_enrich_college(code, name, district=district, autonomy_type=autonomy)
            return m or {}
        except Exception:
            return {}

    def search_cutoffs(
        self,
        branch: Optional[str] = None,
        category: Optional[str] = None,
        min_percentile: Optional[float] = None,
        max_percentile: Optional[float] = None,
        location: Optional[str] = None,
        percentile: Optional[float] = None,
        limit: int = 15,
    ) -> List[Dict[str, Any]]:
        if not self.agent:
            return []

        cat_code = self._normalize_category(category)
        ref_pct = percentile
        if ref_pct is None and min_percentile is not None and max_percentile is not None:
            ref_pct = round((min_percentile + max_percentile) / 2.0, 2)

        # Prefer StructuredCollegeDiscoveryService for deduplicated, location-aware, metric-enriched results
        if self.discovery is not None:
            try:
                branches = [b.strip() for b in branch.split(",") if b.strip()] if branch else ["Computer Engineering"]
                res = self.discovery.discover_colleges(
                    location=location,
                    preferred_branches=branches,
                    category=cat_code,
                    percentile=ref_pct,
                    requested_unique_colleges=max(limit, 24),
                )
                cols = res.get("colleges", [])
                formatted: List[Dict[str, Any]] = []
                for inst in cols:
                    cut = inst.best_cutoff_percentile
                    if min_percentile is not None and (cut is None or cut < min_percentile):
                        # Only filter strictly when no explicit student percentile was supplied
                        if percentile is None:
                            continue
                    if max_percentile is not None and (cut is None or cut > max_percentile):
                        if percentile is None:
                            continue

                    m_info = self._enrich_metrics(inst.institute_code, inst.institute_name, inst.district, inst.autonomy_type)
                    fee_d = inst.fee_data or m_info.get("fee_data") or {}
                    plc_d = inst.placement_data or m_info.get("placement_data") or {}
                    ann_fee = fee_d.get("total_annual_fee") or fee_d.get("annual_tuition_fee")
                    med_pkg = plc_d.get("median_package") or plc_d.get("average_package")
                    high_pkg = plc_d.get("highest_package")
                    naac = fee_d.get("naac_grade")

                    concession = None
                    if isinstance(ann_fee, (int, float)) and ann_fee > 0:
                        try:
                            from scripts.college_metrics_service import CategoryConcessionEngine
                            res_c = CategoryConcessionEngine.calculate_concession(
                                float(ann_fee), cat_code, fee_d.get("annual_tuition_fee"), fee_d.get("development_fee"))
                            concession = res_c.to_dict() if res_c else None
                        except Exception:
                            pass

                    b0 = inst.matching_branches[0] if inst.matching_branches else None
                    formatted.append({
                        "institute_code": inst.institute_code,
                        "institute_name": inst.institute_name,
                        "city": inst.city,
                        "district": inst.district,
                        "autonomy_type": inst.autonomy_type,
                        "branch": b0.canonical_name if b0 else (branch or "Computer Engineering"),
                        "branches": [b.canonical_name for b in inst.matching_branches],
                        "category": b0.seat_category if b0 and b0.seat_category else cat_code,
                        "closing_percentile": cut,
                        "closing_rank": inst.best_closing_rank,
                        "academic_year": b0.academic_year if b0 else None,
                        "round": b0.round_no if b0 else 1,
                        "choice_code": inst.choice_code,
                        "evidence_id": inst.evidence_id,
                        "tier": self._compute_tier(cut, ref_pct),
                        "annual_fee": ann_fee,
                        "concession_data": concession,
                        "median_package": med_pkg,
                        "highest_package": high_pkg,
                        "naac_grade": naac,
                        "popularity_score": inst.popularity_score,
                    })
                    if len(formatted) >= limit:
                        break
                if formatted:
                    return [self._attach_prediction(it, ref_pct) for it in formatted]
            except Exception:
                pass

        # Direct fallback to CutoffAgent.find_colleges with corrected keyword args
        try:
            raw = self.agent.find_colleges(
                branch_query=branch or "Computer",
                category=cat_code,
                min_percentile=min_percentile,
                max_percentile=max_percentile,
                location=location,
                limit=limit,
            )
            if isinstance(raw, list):
                return [self._attach_prediction(it, ref_pct) for it in raw]
        except Exception:
            pass
        return []

    def get_college_detail(
        self,
        institute_code: str,
        category: Optional[str] = None,
        percentile: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        if not self.agent:
            return None

        raw_code = str(institute_code).strip()
        canon_code = raw_code.zfill(5) if raw_code.isdigit() else raw_code
        years_map = self.agent._by_code.get(canon_code) or self.agent._by_code.get(raw_code.lstrip("0"))
        if not years_map:
            return None

        cat_code = self._normalize_category(category)
        try:
            from scripts.college_discovery import get_category_search_priority
            search_cats = get_category_search_priority(cat_code)
        except Exception:
            search_cats = [cat_code, "GOPENS", "GOPENH"]

        latest_year = None
        latest_col = None
        for yr in sorted(years_map.keys(), reverse=True):
            latest_year = yr
            latest_col = years_map[yr]
            break

        if not latest_col:
            return None

        inst_name = latest_col.get("institute_name", f"Institute {canon_code}")
        autonomy = "Autonomous" if "autonomous" in inst_name.lower() else ("Government" if ("government" in inst_name.lower() or "govt" in inst_name.lower()) else "Affiliated")

        m_info = self._enrich_metrics(canon_code, inst_name, "", autonomy)
        fee_d = m_info.get("fee_data") or {}
        plc_d = m_info.get("placement_data") or {}
        pop_d = m_info.get("popularity_signals") or {}

        ann_fee = fee_d.get("total_annual_fee") or fee_d.get("annual_tuition_fee")
        concession = None
        if isinstance(ann_fee, (int, float)) and ann_fee > 0:
            try:
                from scripts.college_metrics_service import CategoryConcessionEngine
                res_c = CategoryConcessionEngine.calculate_concession(
                    float(ann_fee), cat_code, fee_d.get("annual_tuition_fee"), fee_d.get("development_fee"))
                concession = res_c.to_dict() if res_c else None
            except Exception:
                pass

        branches_out: List[Dict[str, Any]] = []
        for b in latest_col.get("branches", []):
            b_name = b.get("branch", "Engineering")
            raw_cc = b.get("course_code") or b.get("choice_code")
            choice_code = None
            try:
                from scripts.branch_taxonomy import format_dte_choice_code
                choice_code = format_dte_choice_code(raw_cc, canon_code, b_name, cat_code)
            except Exception:
                choice_code = str(raw_cc) if raw_cc else None

            cut_pct = None
            cut_rank = None
            matched_cat = cat_code
            ev_id = None
            round_no = 1
            for target_cat in search_cats:
                for c_entry in b.get("categories", []):
                    if c_entry.get("category", "").upper() == target_cat:
                        cutoffs = c_entry.get("cutoffs", [])
                        if cutoffs:
                            c0 = cutoffs[0]
                            cut_pct = c0.get("closing_percentile")
                            cut_rank = c0.get("closing_rank")
                            ev_id = c0.get("evidence_id")
                            round_no = c0.get("round", 1)
                            matched_cat = target_cat
                            break
                if cut_pct is not None:
                    break

            branches_out.append({
                "institute_code": canon_code,
                "branch": b_name,
                "choice_code": choice_code,
                "category": matched_cat,
                "closing_percentile": cut_pct,
                "closing_rank": cut_rank,
                "round": round_no,
                "academic_year": latest_year,
                "evidence_id": ev_id or f"EV-{canon_code}-{matched_cat}-R{round_no}",
                "tier": "unavailable",
            })
            self._attach_prediction(branches_out[-1], percentile)

        # Historical trend across available years for top branch
        history_years: List[Dict[str, Any]] = []
        primary_branch = branches_out[0]["branch"] if branches_out else None
        if primary_branch:
            for yr in sorted(years_map.keys(), reverse=True):
                yr_col = years_map[yr]
                for b in yr_col.get("branches", []):
                    if b.get("branch") == primary_branch:
                        for target_cat in search_cats:
                            for c_entry in b.get("categories", []):
                                if c_entry.get("category", "").upper() == target_cat and c_entry.get("cutoffs"):
                                    c0 = c_entry["cutoffs"][0]
                                    history_years.append({
                                        "academic_year": yr,
                                        "category": target_cat,
                                        "closing_percentile": c0.get("closing_percentile"),
                                        "closing_rank": c0.get("closing_rank"),
                                        "round": c0.get("round", 1),
                                        "evidence_id": c0.get("evidence_id"),
                                    })
                                    break
                            else:
                                continue
                            break
                        break

        return {
            "institute_code": canon_code,
            "institute_name": inst_name,
            "academic_year": latest_year,
            "autonomy_type": fee_d.get("autonomy_type") or autonomy,
            "naac_grade": fee_d.get("naac_grade"),
            "district": fee_d.get("district") or m_info.get("district") or "Maharashtra",
            "category_applied": cat_code,
            "branches": branches_out,
            "historical_trend": history_years,
            "fee_data": fee_d,
            "concession_data": concession,
            "placement_data": plc_d,
            "popularity_score": pop_d.get("overall_score"),
            "source_citation": "Official Maharashtra CET Cell CAP Cutoffs, FRA Fee Orders & NIRF Disclosures",
        }

    def compare_colleges(
        self,
        codes: List[str],
        category: Optional[str] = None,
        branch: Optional[str] = None,
        percentile: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        branch_l = (branch or "computer").strip().lower()
        for code in codes[:4]:
            detail = self.get_college_detail(code, category=category, percentile=percentile)
            if not detail:
                continue
            branches = detail.get("branches", [])
            selected_branch = None
            for b in branches:
                if branch_l in b.get("branch", "").lower():
                    selected_branch = b
                    break
            if not selected_branch and branches:
                selected_branch = branches[0]

            fee_d = detail.get("fee_data") or {}
            plc_d = detail.get("placement_data") or {}
            ann_fee = fee_d.get("total_annual_fee") or fee_d.get("annual_tuition_fee")
            med_pkg = plc_d.get("median_package") or plc_d.get("average_package")
            concession = detail.get("concession_data")

            results.append({
                "institute_code": detail["institute_code"],
                "institute_name": detail["institute_name"],
                "district": detail.get("district", "Maharashtra"),
                "autonomy_type": detail.get("autonomy_type", "Affiliated"),
                "naac_grade": detail.get("naac_grade"),
                "branch": selected_branch.get("branch") if selected_branch else "Engineering",
                "choice_code": selected_branch.get("choice_code") if selected_branch else None,
                "category": selected_branch.get("category") if selected_branch else self._normalize_category(category),
                "closing_percentile": selected_branch.get("closing_percentile") if selected_branch else None,
                "closing_rank": selected_branch.get("closing_rank") if selected_branch else None,
                "academic_year": selected_branch.get("academic_year") if selected_branch else detail.get("academic_year"),
                "round": selected_branch.get("round") if selected_branch else 1,
                "tier": selected_branch.get("tier") if selected_branch else "match",
                "evidence_id": selected_branch.get("evidence_id") if selected_branch else None,
                "annual_fee": ann_fee,
                "concession_data": concession,
                "median_package": med_pkg,
                "highest_package": plc_d.get("highest_package"),
                "popularity_score": detail.get("popularity_score"),
            })
        return results
