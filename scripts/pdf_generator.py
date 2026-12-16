"""
AI-CON PDF Export Module (College Shortlist Report) — English / Marathi / Hindi.

Generates a shareable PDF admission report containing:
  - The student's profile (name, percentile, category, location, branches)
  - Strategic option-form priority (#1, #2, #3, ...) with a chance meter per college
    (Dream / Target / Safe and the margin between the student's percentile and the last cutoff)
  - Grounded MHT-CET historical cutoffs and next-year ML cutoff predictions
  - Verified fee structures (FRA Maharashtra) and audited placement statistics (NIRF)
  - How to order the CAP option form, and statutory notes

Marathi / Hindi text needs the bundled Noto fonts + HarfBuzz shaping (see
admiro_backend/services/reports/pdf_fonts.py); without them the report falls back to English.
"""
from __future__ import annotations

import datetime as _dt
import io
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as _xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

try:
    from admiro_backend.services.reports.pdf_fonts import can_render_devanagari, mix, register
except Exception:  # pragma: no cover - standalone use without the backend package
    def register():
        return {"base": "Helvetica", "bold": "Helvetica-Bold", "deva": None, "deva_bold": None, "shaping": 0}

    def mix(markup: str) -> str:
        return markup

    def can_render_devanagari() -> bool:
        return False


LABELS: Dict[str, Dict[str, str]] = {
    "title": {"en": "Admiro — College Shortlist Report", "mr": "Admiro — कॉलेज यादी अहवाल",
              "hi": "Admiro — कॉलेज सूची रिपोर्ट"},
    "subtitle": {"en": "Based on official MHT-CET CAP cutoffs · DTE Maharashtra",
                 "mr": "अधिकृत एमएचटी-सीईटी कॅप कटऑफवर आधारित · डीटीई महाराष्ट्र",
                 "hi": "आधिकारिक एमएचटी-सीईटी कैप कटऑफ पर आधारित · डीटीई महाराष्ट्र"},
    "prepared_for": {"en": "Prepared for", "mr": "यांच्यासाठी", "hi": "किसके लिए"},
    "generated": {"en": "Generated", "mr": "तयार केले", "hi": "तैयार किया"},
    "goal": {"en": "Goal", "mr": "उद्दिष्ट", "hi": "लक्ष्य"},
    "percentile": {"en": "CET percentile", "mr": "सीईटी पर्सेंटाइल", "hi": "सीईटी परसेंटाइल"},
    "quota": {"en": "Category", "mr": "प्रवर्ग", "hi": "कैटेगरी"},
    "location": {"en": "Location", "mr": "ठिकाण", "hi": "स्थान"},
    "branches": {"en": "Preferred branches", "mr": "पसंतीच्या शाखा", "hi": "पसंदीदा ब्रांच"},
    "total": {"en": "Options", "mr": "पर्याय", "hi": "विकल्प"},
    "h_option": {"en": "Option #<br/>& chance", "mr": "पर्याय #<br/>व संधी", "hi": "विकल्प #<br/>और संभावना"},
    "h_college": {"en": "College", "mr": "कॉलेज", "hi": "कॉलेज"},
    "h_cutoff": {"en": "Branch & cutoff<br/>(last year · predicted)", "mr": "शाखा व कटऑफ<br/>(मागील वर्ष · अंदाज)",
                 "hi": "ब्रांच और कटऑफ<br/>(पिछला साल · अनुमान)"},
    "h_fees": {"en": "Fees & placements", "mr": "फी व प्लेसमेंट", "hi": "फ़ीस और प्लेसमेंट"},
    "h_value": {"en": "Popularity & ROI", "mr": "लोकप्रियता व ROI", "hi": "लोकप्रियता और ROI"},
    "dream": {"en": "Dream", "mr": "स्वप्न", "hi": "ड्रीम"},
    "target": {"en": "Target", "mr": "लक्ष्य", "hi": "टारगेट"},
    "safe": {"en": "Safe", "mr": "सुरक्षित", "hi": "सुरक्षित"},
    "chance_low": {"en": "low chance", "mr": "कमी संधी", "hi": "कम संभावना"},
    "chance_mid": {"en": "fair chance", "mr": "चांगली संधी", "hi": "अच्छी संभावना"},
    "chance_high": {"en": "high chance", "mr": "जास्त संधी", "hi": "अधिक संभावना"},
    "above": {"en": "above cutoff", "mr": "कटऑफपेक्षा जास्त", "hi": "कटऑफ से ऊपर"},
    "below": {"en": "below cutoff", "mr": "कटऑफपेक्षा कमी", "hi": "कटऑफ से नीचे"},
    "code": {"en": "Code", "mr": "कोड", "hi": "कोड"},
    "choice": {"en": "DTE choice code", "mr": "डीटीई चॉइस कोड", "hi": "डीटीई चॉइस कोड"},
    "cutoff": {"en": "Cutoff", "mr": "कटऑफ", "hi": "कटऑफ"},
    "rank": {"en": "Rank", "mr": "रँक", "hi": "रैंक"},
    "predicted": {"en": "Predicted", "mr": "अंदाज", "hi": "अनुमान"},
    "open": {"en": "Allotment open", "mr": "जागा उपलब्ध", "hi": "सीट उपलब्ध"},
    "annual_fee": {"en": "Annual fee", "mr": "वार्षिक फी", "hi": "वार्षिक फ़ीस"},
    "net_fee": {"en": "Net fee", "mr": "निव्वळ फी", "hi": "शुद्ध फ़ीस"},
    "waiver": {"en": "waiver", "mr": "सवलत", "hi": "छूट"},
    "base": {"en": "Base", "mr": "मूळ", "hi": "मूल"},
    "save4": {"en": "4-yr saving", "mr": "4 वर्षांची बचत", "hi": "4 साल की बचत"},
    "total4": {"en": "4-yr total", "mr": "4 वर्षांची एकूण", "hi": "4 साल कुल"},
    "fra_slabs": {"en": "Fee: FRA slabs", "mr": "फी: FRA नुसार", "hi": "फ़ीस: FRA के अनुसार"},
    "median": {"en": "Median CTC", "mr": "मध्यम पगार", "hi": "मीडियन पैकेज"},
    "max": {"en": "Max", "mr": "कमाल", "hi": "अधिकतम"},
    "placement_na": {"en": "Placement: not published", "mr": "प्लेसमेंट: प्रसिद्ध नाही", "hi": "प्लेसमेंट: प्रकाशित नहीं"},
    "pop": {"en": "Popularity", "mr": "लोकप्रियता", "hi": "लोकप्रियता"},
    "roi_basis": {"en": "Median ÷ 4-yr tuition", "mr": "मध्यम पगार ÷ 4 वर्षांची फी", "hi": "मीडियन ÷ 4 साल की फ़ीस"},
    "roi_pending": {"en": "ROI: data pending", "mr": "ROI: माहिती उपलब्ध नाही", "hi": "ROI: डेटा उपलब्ध नहीं"},
    "audit_safe": {"en": "Option-form check: looks safe (0 critical issues)",
                   "mr": "ऑप्शन फॉर्म तपासणी: सुरक्षित दिसते (0 गंभीर चुका)",
                   "hi": "ऑप्शन फ़ॉर्म जाँच: सुरक्षित लगता है (0 गंभीर गलतियाँ)"},
    "audit_review": {"en": "Option-form check: review suggested ({n} warnings)",
                     "mr": "ऑप्शन फॉर्म तपासणी: पुन्हा पाहा ({n} सूचना)",
                     "hi": "ऑप्शन फ़ॉर्म जाँच: दोबारा देखें ({n} चेतावनी)"},
    "audit_critical": {"en": "Option-form check: critical issues ({n})", "mr": "ऑप्शन फॉर्म तपासणी: गंभीर चुका ({n})",
                       "hi": "ऑप्शन फ़ॉर्म जाँच: गंभीर गलतियाँ ({n})"},
    "how_title": {"en": "How to fill your option form", "mr": "ऑप्शन फॉर्म कसा भरावा", "hi": "ऑप्शन फ़ॉर्म कैसे भरें"},
    "how_1": {"en": "Put Dream colleges first, then Target, then Safe — CAP gives you the highest option you qualify for, so a Dream option never hurts.",
              "mr": "आधी स्वप्न कॉलेज, नंतर लक्ष्य, नंतर सुरक्षित कॉलेज लिहा — कॅपमध्ये तुम्ही पात्र असलेला सर्वात वरचा पर्याय मिळतो, त्यामुळे स्वप्न पर्यायाचे नुकसान होत नाही.",
              "hi": "पहले ड्रीम कॉलेज, फिर टारगेट, फिर सुरक्षित कॉलेज रखें — कैप में आपको सबसे ऊपर वाला वह विकल्प मिलता है जिसके आप योग्य हैं, इसलिए ड्रीम विकल्प से नुकसान नहीं होता।"},
    "how_2": {"en": "Keep at least 5 Safe options so you are sure of a seat.",
              "mr": "जागा नक्की मिळावी म्हणून किमान 5 सुरक्षित पर्याय ठेवा.",
              "hi": "सीट पक्की करने के लिए कम से कम 5 सुरक्षित विकल्प रखें।"},
    "how_3": {"en": "Only list colleges you would actually join: an allotted first option is auto-frozen.",
              "mr": "ज्या कॉलेजमध्ये खरोखर प्रवेश घ्याल तेच लिहा: पहिला पर्याय मिळाल्यास तो आपोआप फ्रीज होतो.",
              "hi": "सिर्फ़ वही कॉलेज भरें जिनमें सच में दाख़िला लेंगे: पहला विकल्प मिलने पर वह अपने-आप फ़्रीज़ हो जाता है।"},
    "disclaimer": {
        "en": "Cutoffs and ranks come from official DTE Maharashtra CAP data; fees from FRA Maharashtra; placements from NIRF / college disclosures. Predictions are estimates. No cutoff or seat allotment is guaranteed.",
        "mr": "कटऑफ व रँक अधिकृत डीटीई महाराष्ट्र कॅप माहितीवरून; फी FRA महाराष्ट्रकडून; प्लेसमेंट NIRF / कॉलेजच्या माहितीवरून. अंदाज हे अंदाजच आहेत. कोणताही कटऑफ किंवा जागा हमखास नाही.",
        "hi": "कटऑफ और रैंक आधिकारिक डीटीई महाराष्ट्र कैप डेटा से; फ़ीस FRA महाराष्ट्र से; प्लेसमेंट NIRF / कॉलेज की जानकारी से। अनुमान केवल अनुमान हैं। कोई कटऑफ या सीट गारंटीड नहीं है।"},
}


def _L(key: str, lang: str, **kw) -> str:
    entry = LABELS[key]
    return (entry.get(lang) or entry["en"]).format(**kw)


def _format_currency(val: Optional[float]) -> str:
    """Readable Indian lakhs/thousands."""
    if not val or val <= 0:
        return "—"
    if val >= 100000:
        return f"Rs. {val / 100000.0:.2f}L"
    return f"Rs. {val:,.0f}"


def _tier_key(tier: Any) -> str:
    t = str(tier or "").lower()
    if "reach" in t or "dream" in t or "ambitious" in t:
        return "dream"
    if "safe" in t or "attainable" in t:
        return "safe"
    return "target"


_TIER_STYLE = {"dream": ("#DC2626", "chance_low"), "target": ("#2563EB", "chance_mid"), "safe": ("#059669", "chance_high")}


def generate_college_list_pdf(
    query_title: str,
    colleges: List[Dict[str, Any]],
    user_context: Optional[Dict[str, Any]] = None,
    language: str = "en",
) -> bytes:
    """Generate the shortlist report as PDF bytes in English, Marathi or Hindi."""
    lang = language if language in ("en", "mr", "hi") else "en"
    if lang != "en" and not can_render_devanagari():
        lang = "en"  # never ship broken Devanagari
    fonts = register()
    base, bold = fonts["base"], fonts["bold"]
    shaping = fonts["shaping"]

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=28, leftMargin=28, topMargin=28, bottomMargin=28,
                            title=_L("title", lang), author="Admiro")
    styles = getSampleStyleSheet()

    def style(name, **kw):
        kw.setdefault("fontName", base)
        return ParagraphStyle(name, parent=styles["Normal"], shaping=shaping, **kw)

    header_style = style("DocHeader", fontSize=17, leading=24, textColor=colors.HexColor("#14261C"), fontName=bold,
                         spaceAfter=2)
    subheader_style = style("DocSub", fontSize=9, leading=13, textColor=colors.HexColor("#5E7F4A"), fontName=bold,
                            spaceAfter=8)
    meta_style = style("Meta", fontSize=8.5, leading=13, textColor=colors.HexColor("#334155"))
    cell_center = style("CellC", fontSize=8, leading=11, fontName=bold, alignment=1,
                        textColor=colors.HexColor("#0F172A"))
    cell = style("Cell", fontSize=7.5, leading=10.5, textColor=colors.HexColor("#1E293B"))
    cell_header = style("CellH", fontSize=8, leading=11, fontName=bold, textColor=colors.white, alignment=1)
    h2 = style("H2", fontSize=10.5, leading=15, fontName=bold, textColor=colors.HexColor("#14261C"), spaceBefore=4)
    small = style("Small", fontSize=7, leading=10, textColor=colors.HexColor("#64748B"))

    def P(markup: str, st) -> Paragraph:
        return Paragraph(mix(markup), st)

    # User-controlled text is escaped: ReportLab Paragraph parses markup, and an <img src=...> tag would make
    # the server fetch arbitrary URLs/files (SSRF).
    def _e(v: Any) -> str:
        return _xml_escape(str(v))

    ctx = user_context or {}
    story = [
        P(_e(_L("title", lang)), header_style),
        P(_e(_L("subtitle", lang)), subheader_style),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#F2C94C"), spaceAfter=8),
    ]

    lines = []
    name = ctx.get("name")
    head = []
    if name and str(name).lower() != "student":
        head.append(f"<b>{_e(_L('prepared_for', lang))}:</b> {_e(name)}")
    head.append(f"<b>{_e(_L('generated', lang))}:</b> {_dt.date.today().strftime('%d/%m/%Y')}")
    lines.append(" &nbsp;|&nbsp; ".join(head))
    lines.append(f"<b>{_e(_L('goal', lang))}:</b> {_e(query_title)}")
    parts = []
    student_pct = None
    if ctx.get("percentile"):
        try:
            student_pct = float(ctx["percentile"])
        except (TypeError, ValueError):
            student_pct = None
        parts.append(f"<b>{_e(_L('percentile', lang))}:</b> {_e(ctx['percentile'])}")
    if ctx.get("category"):
        parts.append(f"<b>{_e(_L('quota', lang))}:</b> {_e(ctx['category'])}")
    loc = ctx.get("location") or ctx.get("district")
    if loc and loc != "Maharashtra":
        parts.append(f"<b>{_e(_L('location', lang))}:</b> {_e(loc)}")
    if ctx.get("preferred_branches"):
        b_list = ctx["preferred_branches"]
        parts.append(f"<b>{_e(_L('branches', lang))}:</b> "
                     f"{_e(', '.join(map(str, b_list)) if isinstance(b_list, list) else b_list)}")
    parts.append(f"<b>{_e(_L('total', lang))}:</b> {len(colleges)}")
    lines.append(" &nbsp;|&nbsp; ".join(parts))

    try:
        from scripts.cap_blunder_auditor import CAPOptionFormAuditor
        audit = CAPOptionFormAuditor().audit_option_form(colleges, ctx)
        if audit.risk_level == "SAFE":
            lines.append(f"<font color='#059669'><b>{_e(_L('audit_safe', lang))}</b></font>")
        elif audit.risk_level == "MODERATE_RISK":
            lines.append(f"<font color='#D97706'><b>{_e(_L('audit_review', lang, n=audit.blunders_count))}</b></font>")
        else:
            lines.append(f"<font color='#DC2626'><b>{_e(_L('audit_critical', lang, n=audit.critical_count or audit.blunders_count))}</b></font>")
    except Exception:
        pass

    story.append(P("<br/>".join(lines), meta_style))
    story.append(Spacer(1, 10))

    cms = None
    try:
        from scripts.college_metrics_service import CollegeMetricsService
        cms = CollegeMetricsService.get_instance()
    except Exception:
        pass

    table_data = [[P(_L("h_option", lang), cell_header), P(_e(_L("h_college", lang)), cell_header),
                   P(_L("h_cutoff", lang), cell_header), P(_e(_L("h_fees", lang)), cell_header),
                   P(_e(_L("h_value", lang)), cell_header)]]

    for idx, c in enumerate(colleges, 1):
        raw_code = str(c.get("institute_code") or "")
        code = raw_code.zfill(5) if raw_code.isdigit() else raw_code
        cname = c.get("institute_name", "Unknown Institute")
        priority = c.get("cap_priority", idx)
        tkey = _tier_key(c.get("tier", "Target"))
        tcolor, chance_key = _TIER_STYLE[tkey]

        cut_pct = c.get("cutoff_percentile")
        if cut_pct is None and isinstance(c.get("top_cutoff"), dict):
            cut_pct = c["top_cutoff"].get("closing_percentile")
        margin = ""
        if student_pct is not None and cut_pct is not None:
            try:
                diff = student_pct - float(cut_pct)
                margin = (f"<br/><font size='6.5' color='#475569'>{'+' if diff >= 0 else '-'}{abs(diff):.2f} "
                          f"{_e(_L('above' if diff >= 0 else 'below', lang))}</font>")
            except (TypeError, ValueError):
                margin = ""
        col_opt = (f"<b>#{_e(priority)}</b><br/><font color='{tcolor}'><b>{_e(_L(tkey, lang))}</b></font>"
                   f"<br/><font size='6.5' color='{tcolor}'>{_e(_L(chance_key, lang))}</font>{margin}")

        fee_d = c.get("fee_data") if isinstance(c.get("fee_data"), dict) else {}
        plc_d = c.get("placement_data") if isinstance(c.get("placement_data"), dict) else {}
        if (not fee_d or not plc_d) and cms and code:
            m_lookup = cms.get_metrics_for_code(code)
            if not m_lookup and cname:
                m_lookup = cms.get_or_enrich_college(code, cname, district=c.get("district") or c.get("city"),
                                                     autonomy_type=c.get("autonomy_type"))
            if m_lookup:
                fee_d = fee_d or m_lookup.get("fee_data", {})
                plc_d = plc_d or m_lookup.get("placement_data", {})
                if not c.get("popularity_score") and m_lookup.get("popularity_signals"):
                    c["popularity_score"] = m_lookup["popularity_signals"].get("overall_score")

        autonomy = c.get("autonomy_type") or c.get("institution_type") or ""
        district = c.get("district") or c.get("city") or ""
        naac = c.get("naac_grade") or fee_d.get("naac_grade")  # never invent a grade
        choice_code = c.get("choice_code")
        col_name = f"<b>{_e(cname)}</b>"
        if choice_code:
            col_name += f"<br/><font color='#2563EB'><b>{_e(_L('choice', lang))}: {_e(choice_code)}</b></font>"
        meta_bits = [f"{_e(_L('code', lang))}: {_e(code)}"] + [_e(x) for x in (district, autonomy) if x]
        col_name += f"<br/><font color='#64748B'>{' &nbsp;|&nbsp; '.join(meta_bits)}</font>"
        if naac:
            col_name += f"<br/><font color='#0284C7'>NAAC: {_e(naac)}</font>"

        branch_name = c.get("branch") or (c.get("top_cutoff") or {}).get("branch") or ""
        closing_rk = c.get("closing_rank")
        if cut_pct is not None:
            pct_str = f"<b>{float(cut_pct):.2f}</b>"
            if closing_rk:
                pct_str += f" <font color='#64748B'>({_e(_L('rank', lang))} #{int(closing_rk):,})</font>"
        else:
            pct_str = f"<font color='#64748B'>{_e(_L('open', lang))}</font>"
        pred_str = ""
        if c.get("predicted_cutoff") is not None:
            pred_str = f"<br/><font color='#7C3AED'>{_e(_L('predicted', lang))}: ~{float(c['predicted_cutoff']):.2f}</font>"
            if c.get("predicted_rank"):
                pred_str += f" <font color='#64748B'>(#{int(c['predicted_rank']):,})</font>"
        col_cutoff = (f"<b>{_e(branch_name)}</b><br/>" if branch_name else "") + \
            f"{_e(_L('cutoff', lang))}: {pct_str}{pred_str}"

        ann_fee = fee_d.get("total_annual_fee") or fee_d.get("annual_tuition_fee") or c.get("annual_tuition_fee")
        total_4yr = fee_d.get("total_degree_cost") or (ann_fee * 4 if ann_fee else None)
        med_pkg = plc_d.get("median_package") or plc_d.get("average_package") or plc_d.get("amount") or c.get("median_package")
        highest_pkg = plc_d.get("highest_package")
        concession = c.get("concession_data")
        if concession and concession.get("waiver_percentage", 0) > 0:
            savings = concession.get("total_4yr_savings", 0)
            fee_str = (f"{_e(_L('net_fee', lang))}: <b>{_format_currency(concession.get('effective_annual_fee'))}</b> "
                       f"<font color='#059669'>({concession['waiver_percentage']:.0f}% {_e(_L('waiver', lang))})</font>")
            tot_str = (f"<br/><font color='#64748B'>{_e(_L('base', lang))}: {_format_currency(ann_fee)} | "
                       f"{_e(_L('save4', lang))}: Rs. {savings / 100000:.1f}L</font>")
        elif ann_fee:
            fee_str = f"{_e(_L('annual_fee', lang))}: <b>{_format_currency(ann_fee)}</b>"
            tot_str = f"<br/><font color='#64748B'>{_e(_L('total4', lang))}: {_format_currency(total_4yr)}</font>" if total_4yr else ""
        else:
            fee_str, tot_str = _e(_L("fra_slabs", lang)), ""
        if med_pkg:
            plc_str = f"<br/>{_e(_L('median', lang))}: <b><font color='#059669'>{_format_currency(med_pkg)}</font></b>"
            if highest_pkg:
                plc_str += f" <font color='#64748B'>({_e(_L('max', lang))} {_format_currency(highest_pkg)})</font>"
        else:
            plc_str = f"<br/><font color='#64748B'>{_e(_L('placement_na', lang))}</font>"
        col_fin = fee_str + tot_str + plc_str

        pop_val = c.get("popularity_score")
        pop_str = (f"<b>{_e(_L('pop', lang))}: {float(pop_val):.0f}/100</b><br/>" if pop_val is not None
                   else f"<b>{_e(_L('pop', lang))}: —</b><br/>")
        roi_ratio, roi_tier = c.get("roi_ratio"), c.get("roi_tier")
        if roi_ratio:
            roi = f"<b><font color='#059669'>ROI: {float(roi_ratio):.2f}x</font></b><br/><font color='#64748B' size='6'>{_e(_L('roi_basis', lang))}</font>"
        elif roi_tier and "not computable" not in str(roi_tier).lower():
            roi = f"<b><font color='#059669'>ROI: {_e(roi_tier)}</font></b>"
        elif ann_fee and med_pkg and total_4yr:
            roi = f"<b><font color='#059669'>ROI: {med_pkg / total_4yr:.2f}x</font></b><br/><font color='#64748B' size='6'>{_e(_L('roi_basis', lang))}</font>"
        else:
            roi = f"<font color='#64748B'>{_e(_L('roi_pending', lang))}</font>"

        table_data.append([P(col_opt, cell_center), P(col_name, cell), P(col_cutoff, cell), P(col_fin, cell),
                           P(pop_str + roi, cell)])

    t = Table(table_data, colWidths=[0.85 * inch, 2.25 * inch, 1.75 * inch, 1.55 * inch, 1.15 * inch], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14261C")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F0E3")]),
    ]))
    story += [t, Spacer(1, 12), P(_e(_L("how_title", lang)), h2)]
    for k in ("how_1", "how_2", "how_3"):
        story.append(P(f"• {_e(_L(k, lang))}", meta_style))
    story += [Spacer(1, 10), P(_e(_L("disclaimer", lang)), small)]

    doc.build(story)
    return buffer.getvalue()
