# -*- coding: utf-8 -*-
import re
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[A-Za-z]{2,}$")


def _check_email(v: str) -> str:
    v = (v or "").strip().lower()
    if len(v) > 254 or not _EMAIL_RE.match(v):
        raise ValueError("Enter a valid email address.")
    return v


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., max_length=254)
    password: str = Field(..., min_length=1, max_length=128)
    consent: bool = Field(True, description="Consent to the Privacy Policy & Terms (DPDP Act).")
    referral_code: Optional[str] = Field(None, max_length=24, description="Code of the friend who invited you.")

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _check_email(v)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name is required.")
        return v


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., max_length=4096)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = Field(None, max_length=4096)
    everywhere: bool = False


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., max_length=254)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., max_length=4096)
    new_password: str = Field(..., min_length=1, max_length=128)


class DeleteAccountRequest(BaseModel):
    password: str = Field("", max_length=128)
    google_id_token: Optional[str] = Field(None, max_length=4096,
                                           description="Google-only accounts confirm with a fresh Google sign-in.")


class GoogleLoginRequest(BaseModel):
    id_token: str = Field(..., min_length=20, max_length=4096)
    consent: bool = Field(False, description="Privacy Policy and Terms accepted (needed only for a new account).")
    password: Optional[str] = Field(None, max_length=128,
                                    description="Only to link Google to an existing password account.")
    referral_code: Optional[str] = Field(None, max_length=32)


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    role: Optional[str] = "student"
    created_at: Optional[str] = None


class AuthResponse(BaseModel):
    success: bool
    token: str
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None
    user: Dict[str, Any]
