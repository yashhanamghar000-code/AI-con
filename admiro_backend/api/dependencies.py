# -*- coding: utf-8 -*-
"""
FastAPI Dependency Providers.
Enables clean Dependency Injection into route handlers.
"""

from typing import Optional
from fastapi import Header, Query, Request
from admiro_backend.container import container
from admiro_backend.core.exceptions import AuthenticationError
from admiro_backend.core.security import (  # noqa: F401  (re-exported for routes)
    Principal, get_principal, require_user, require_roles, require_subscription, ensure_owner,
)


def get_auth_service():
    return container.auth_service

def get_onboarding_service():
    return container.onboarding_service

def get_chat_service():
    return container.chat_service

def get_cutoff_service():
    return container.cutoff_service

def get_resolver_service():
    return container.resolver_service

def get_document_service():
    return container.document_service

def get_subscription_service():
    return container.subscription_service

def get_career_service():
    return container.career_service

def get_token_provider():
    return container.token_provider


def extract_raw_token(authorization: Optional[str] = Header(None), token: Optional[str] = Query(None)) -> Optional[str]:
    return container.token_provider.extract_token_from_header(authorization, token)


def get_current_user_id(authorization: Optional[str] = Header(None), token: Optional[str] = Query(None)) -> Optional[str]:
    raw_token = extract_raw_token(authorization, token)
    if not raw_token:
        return None
    try:
        payload = container.token_provider.decode_token(raw_token)
        return payload.get("sub")
    except AuthenticationError:
        return None


def get_client_ip(request: Request) -> str:
    from admiro_backend.core.middleware import client_ip
    return client_ip(request.scope)
