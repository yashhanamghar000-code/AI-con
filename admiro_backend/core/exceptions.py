# -*- coding: utf-8 -*-
"""
Domain Exceptions for Admiro Platform.
Decouples domain business errors from HTTP transport layer.
"""

class AdmiroException(Exception):
    """Base domain exception."""
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message

class EntityNotFoundError(AdmiroException):
    """Raised when a requested entity (User, Profile, College) is not found."""
    pass

class AuthenticationError(AdmiroException):
    """Raised when authentication credentials or token are invalid or expired."""
    pass

class AuthorizationError(AdmiroException):
    """Raised when a user attempts to access a resource belonging to another tenant."""
    pass

class ValidationError(AdmiroException):
    """Raised when domain business rules are violated by input data."""
    pass

class ConflictError(AdmiroException):
    """Raised on state conflicts, such as duplicate user registration."""
    pass

class GoogleLinkRequiredError(ConflictError):
    """Google sign-in for an email that already has a password account: the password must be confirmed once."""
    code = "google_link_required"


class SubscriptionRequiredError(AdmiroException):
    """Raised when an authenticated user without an active subscription calls a paid endpoint (HTTP 402)."""
    code = "SUBSCRIPTION_REQUIRED"


class PayloadTooLargeError(AdmiroException):
    """Raised when an upload exceeds its size limit (HTTP 413)."""
    pass


class ServiceUnavailableError(AdmiroException):
    """Raised when an optional backend capability (payments, transcription) is not configured (HTTP 503)."""

    def __init__(self, message: str, code: str = "service_unavailable"):
        super().__init__(message)
        self.code = code
