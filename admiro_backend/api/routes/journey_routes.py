# -*- coding: utf-8 -*-
"""Journey API: official-event feed, per-user checklist and notifications, admin ingestion (subscribers only)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from admiro_backend.api.dependencies import Principal, require_roles, require_subscription, require_user
from admiro_backend.container import container
from admiro_backend.services.journey.journey_service import JourneyError, JourneyService

router = APIRouter(prefix="/api/journey", tags=["Journey"], dependencies=[Depends(require_subscription)])


def _svc() -> JourneyService:
    return container.journey_service_factory()


class ChecklistUpdate(BaseModel):
    done: bool


class EventIn(BaseModel):
    cycle_year: str = Field(..., pattern=r"^20\d{2}-\d{2}$")
    title: str = Field(..., min_length=5, max_length=300)
    source_url: str = Field(..., max_length=500)
    event_type: Optional[str] = None
    description: str = Field("", max_length=2000)
    scheduled_start: Optional[str] = None
    scheduled_end: Optional[str] = None
    actual_date: Optional[str] = None
    status: str = "scheduled"


@router.get("/events")
def events(cycle_year: Optional[str] = None):
    """Official events with source, last-verified time and an honest verification state."""
    return {"success": True, **_svc().list_events(cycle_year)}


@router.get("/events/{event_id}/revisions")
def event_revisions(event_id: str):
    return {"success": True, "revisions": _svc().revisions(event_id)}


@router.get("/checklist")
def checklist(principal: Principal = Depends(require_user)):
    return {"success": True, "items": _svc().get_checklist(principal.user_id)}


@router.put("/checklist/{item_key}")
def set_item(item_key: str, body: ChecklistUpdate, principal: Principal = Depends(require_user)):
    try:
        _svc().set_checklist_item(principal.user_id, item_key, body.done)
    except JourneyError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"success": True}


@router.get("/notifications")
def notifications(unread: bool = False, principal: Principal = Depends(require_user)):
    return {"success": True, "notifications": _svc().notifications(principal.user_id, unread)}


@router.post("/notifications/{notif_id}/read")
def read_notification(notif_id: int, principal: Principal = Depends(require_user)):
    _svc().mark_read(principal.user_id, notif_id)
    return {"success": True}


@router.post("/admin/events")
def admin_upsert(body: EventIn, principal: Principal = Depends(require_roles("admin"))):
    try:
        res = _svc().upsert_event(**body.model_dump())
    except JourneyError as e:
        raise HTTPException(status_code=422, detail=str(e))
    container.db_manager.record_audit_event("journey_event_upsert", user_id=principal.user_id, detail=res["event_id"])
    return {"success": True, **res}
