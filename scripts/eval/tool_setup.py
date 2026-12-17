# -*- coding: utf-8 -*-
"""Set up the student used by the chat tool questions, and compute their expected answers.

The student has a saved profile (OBC, 91 percentile, Pune) and an option form built from it. For each
tool question the expected numbers come from the Tools page APIs (/api/admission/simulate,
/api/admission/costs, /api/admission/allotment) for this same student, so the test checks that chat
and the Tools pages give identical results.
"""
from __future__ import annotations

import uuid
from typing import Any, Dict

_STATE: Dict[str, Any] = {}


def _student(client: Any) -> Dict[str, str]:
    if "headers" in _STATE:
        return _STATE["headers"]
    base = dict(client.headers)
    r = client.post("/api/auth/register", {"name": "Eval Tool Student", "email": f"evaltool_{uuid.uuid4().hex[:12]}@example.com",
                                           "password": "Passw0rd123"}).json()
    client.headers = {"Authorization": f"Bearer {r['token']}"}
    co = client.post("/api/subscription/checkout", {"plan_id": "cap_season"}).json()
    client.post("/api/subscription/activate", {"order_id": co["checkout"]["order_id"]})
    client.post("/api/onboarding/save", {
        "user_id": r["user"]["id"], "current_step": 5, "is_confirmed": True,
        "personal_info": {"fullName": "Eval Tool Student", "category": "OBC", "district": "Pune"},
        "academic_info": {"category": "OBC", "exam": "MHT-CET"}, "marks_info": {"mht_cet_percentile": 91},
        "interests_info": {"branches": ["Computer Engineering"], "locations": ["Pune"]}})
    built = client.post("/api/admission/option-form/build", {}).json()
    client._c.put("/api/admission/option-form", json={"choices": built["choices"]}, headers=client.headers)
    _STATE.update(headers=client.headers, base=base, choices=built["choices"])
    client.headers = base
    return _STATE["headers"]


def _dig(d: Any, path: str) -> Any:
    for part in path.split("."):
        if isinstance(d, list):
            try:
                d = d[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(d, dict):
            d = d.get(part)
        else:
            return None
    return d


def prepare(client: Any, case: Dict[str, Any]) -> None:
    """Called before every case: tool cases run as the tool student, everything else as the base user."""
    if case["kind"] != "tool":
        if "base" in _STATE:
            client.headers = _STATE["base"]
        return
    client.headers = _student(client)
    exp = case["expect"]
    expected: Dict[str, Any] = {}
    if exp.get("api"):
        res = client.post(exp["api"], {**exp.get("body", {}), "language": case["lang"]}).json()
        expected = {k: _dig(res, k) for k in exp.get("compare", [])}
    elif exp.get("allot_pref"):
        c = _STATE["choices"][exp["allot_pref"] - 1]
        res = client.post("/api/admission/allotment", {
            "cap_round": exp["allot_round"], "allotted": True, "preference_no": exp["allot_pref"],
            "institute_code": c.get("institute_code"), "institute_name": c.get("institute_name"),
            "branch": c.get("branch"), "choice_code": c.get("choice_code"), "language": case["lang"]}).json()
        expected = {k: _dig(res, k) for k in exp.get("compare", [])}
    exp["data_equals"] = expected
