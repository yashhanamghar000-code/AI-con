# -*- coding: utf-8 -*-
"""
Onboarding Domain Service.
Coordinates profile persistence, tenant validation, and stream evaluation.
"""

from typing import Dict, Any, Optional
from admiro_backend.core.interfaces.repository_interface import IProfileRepository
from admiro_backend.core.interfaces.stream_interface import IStreamEngine
from admiro_backend.core.exceptions import AuthorizationError, EntityNotFoundError

class OnboardingService:
    """Manages student profile lifecycle with strict tenant isolation."""

    def __init__(self, profile_repo: IProfileRepository, stream_engine: IStreamEngine):
        self.profile_repo = profile_repo
        self.stream_engine = stream_engine

    @staticmethod
    def empty_profile(user_id: str) -> Dict[str, Any]:
        """Clean baseline structure without fabricated scores/preferences."""
        return {
            "user_id": user_id,
            "current_step": 1,
            "is_new_profile": True,
            "personal_info": {},
            "academic_info": {},
            "marks_info": {},
            "interests_info": {},
            "selected_stream": None,
            "is_confirmed": False,
        }

    def save_profile(self, user_id: str, payload: Dict[str, Any], authenticated_user_id: Optional[str] = None) -> Dict[str, Any]:
        """Persist a profile. Writes are only ever bound to the authenticated user."""
        if not authenticated_user_id:
            raise AuthorizationError("Authentication required to save a profile.")
        effective_uid = authenticated_user_id

        existing = self.profile_repo.get_by_user_id(effective_uid) or {}
        merged = {**existing, **{k: v for k, v in payload.items() if k != "token"}, "user_id": effective_uid}

        self.profile_repo.upsert(effective_uid, merged)
        return {"success": True, "user_id": effective_uid, "saved_step": merged.get("current_step", 1)}

    def get_profile(self, user_id: str, authenticated_user_id: Optional[str] = None) -> Dict[str, Any]:
        if not authenticated_user_id:
            raise AuthorizationError("Authentication required to view a profile.")
        if user_id != authenticated_user_id:
            raise AuthorizationError("Access denied. You cannot inspect another student's profile.")

        return self.profile_repo.get_by_user_id(user_id) or self.empty_profile(user_id)

    def calculate_stream(self, marks: Dict[str, Any], interests: Dict[str, Any], aptitude_scores: Dict[str, Any]) -> Dict[str, Any]:
        return self.stream_engine.recommend(marks, interests, aptitude_scores)
