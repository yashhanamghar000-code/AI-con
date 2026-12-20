# -*- coding: utf-8 -*-
from .auth_routes import router as auth_router
from .onboarding_routes import router as onboarding_router
from .stream_routes import router as stream_router
from .chat_routes import router as chat_router
from .college_routes import router as college_router
from .admin_routes import router as admin_router
from .journey_routes import router as journey_router
from .subscription_routes import router as subscription_router
from .career_routes import router as career_router
from .admission_routes import router as admission_router
from .growth_routes import router as growth_router
from .admin_panel_routes import router as admin_panel_router
from .config_routes import router as config_router

__all__ = [
    "auth_router",
    "onboarding_router",
    "stream_router",
    "chat_router",
    "college_router",
    "admin_router",
    "journey_router",
    "subscription_router",
    "career_router",
    "admission_router",
    "growth_router",
    "admin_panel_router",
    "config_router",
]
