# -*- coding: utf-8 -*-
"""Admission tools API: option-form builder/checker, allotment advice, alerts (push tokens), college extras."""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field

from admiro_backend.api.dependencies import Principal, require_subscription, require_user
from admiro_backend.container import container

router = APIRouter(prefix="/api/admission", tags=["Admission tools"])


class OptionFormBody(BaseModel):
    choices: List[Dict[str, Any]] = Field(default_factory=list, max_length=300)
    language: str = Field("en", max_length=5)


class AllotmentBody(BaseModel):
    cap_round: int = Field(1, ge=1, le=6)
    allotted: bool = True
    institute_name: Optional[str] = Field(None, max_length=200)
    institute_code: Optional[str] = Field(None, max_length=12)
    branch: Optional[str] = Field(None, max_length=120)
    choice_code: Optional[str] = Field(None, max_length=12)
    preference_no: Optional[int] = Field(None, ge=1, le=300)
    last_round: bool = False
    language: str = Field("en", max_length=5)


class SimulateBody(BaseModel):
    choices: Optional[List[Dict[str, Any]]] = Field(None, max_length=300)
    year: Optional[str] = Field(None, max_length=7)
    percentile: Optional[float] = Field(None, ge=0, le=100)
    female: bool = False
    language: str = Field("en", max_length=5)


class CostBody(BaseModel):
    institute_codes: List[str] = Field(default_factory=list, max_length=12)
    income_band: Optional[str] = Field(None, pattern=r"^(upto_2_5|upto_8|above_8)$")
    female: bool = False
    tfws_seat: bool = False
    hostel_mess: float = Field(0, ge=0, le=1_000_000)
    travel: float = Field(0, ge=0, le=1_000_000)
    books_other: float = Field(0, ge=0, le=1_000_000)
    language: str = Field("en", max_length=5)


class PushTokenBody(BaseModel):
    token: str = Field(..., max_length=255)
    platform: str = Field("android", max_length=10)
    language: Optional[str] = Field(None, max_length=5)


def _svc():
    return container.admission_service


# ------------------------------------------------------------------ option form
@router.get("/option-form")
def get_option_form(language: str = Query("en", max_length=5), principal: Principal = Depends(require_subscription)):
    return {"success": True, **_svc().get_option_form(principal.user_id, language)}


@router.put("/option-form")
def save_option_form(body: OptionFormBody, principal: Principal = Depends(require_subscription)):
    return {"success": True, **_svc().save_option_form(principal.user_id, body.choices, body.language)}


@router.post("/option-form/build")
def build_option_form(language: str = Query("en", max_length=5), principal: Principal = Depends(require_subscription)):
    """A suggested dream / target / safe mix from the profile. Not saved until the student saves it."""
    return {"success": True, **_svc().build_option_form(principal.user_id, language)}


@router.post("/option-form/check")
def check_option_form(body: OptionFormBody, principal: Principal = Depends(require_subscription)):
    return {"success": True, "audit": _svc().audit(principal.user_id, body.choices, body.language)}


@router.get("/option-form/export.csv")
def export_option_form(principal: Principal = Depends(require_subscription)):
    return Response(content="﻿" + _svc().export_csv(principal.user_id), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="Admiro_Option_Form.csv"', "Cache-Control": "no-store"})


# -------------------------------------------------------------------- allotment
@router.post("/simulate")
def simulate_rounds(body: SimulateBody, principal: Principal = Depends(require_subscription)):
    return _svc().simulate(principal.user_id, body.model_dump(), body.language)


@router.post("/costs")
def four_year_costs(body: CostBody, principal: Principal = Depends(require_subscription)):
    return _svc().costs(principal.user_id, body.model_dump(), body.language)


@router.post("/allotment")
def record_allotment(body: AllotmentBody, principal: Principal = Depends(require_subscription)):
    data = body.model_dump()
    lang = data.pop("language")
    return {"success": True, **_svc().record_allotment(principal.user_id, data, lang)}


@router.get("/allotment")
def allotment_history(principal: Principal = Depends(require_subscription)):
    svc = _svc()
    return {"success": True, "history": svc.allotment_history(principal.user_id),
            "prefill": svc.allotment_prefill(principal.user_id)}


# --------------------------------------------------------------------- colleges
@router.get("/colleges/{institute_code}/extras")
def college_extras(institute_code: str, district: Optional[str] = Query(None, max_length=60),
                   principal: Principal = Depends(require_subscription)):
    return {"success": True, "extras": _svc().college_extras(institute_code, principal.user_id, district)}


# ----------------------------------------------------------------------- alerts
@router.post("/push-tokens")
def register_push_token(body: PushTokenBody, principal: Principal = Depends(require_user)):
    container.push_service.register(principal.user_id, body.token, body.platform, body.language)
    return {"success": True, "push_enabled": container.push_service.enabled}


@router.delete("/push-tokens")
def unregister_push_token(token: str = Query(..., max_length=255), principal: Principal = Depends(require_user)):
    container.push_service.unregister(principal.user_id, token)
    return {"success": True}
