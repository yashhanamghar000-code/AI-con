# -*- coding: utf-8 -*-
"""
Standardized error envelope for every API error:

    {"success": false, "detail": "<message>",
     "error": {"code": "<machine_code>", "message": "<message>", "request_id": "<id>"}}

``detail`` is kept for backward compatibility with existing web/mobile clients.
Unhandled exceptions never leak internals: clients get a generic message plus
the request id, and the full traceback goes to logs/Sentry.
"""

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from admiro_backend.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    EntityNotFoundError,
    PayloadTooLargeError,
    ServiceUnavailableError,
    SubscriptionRequiredError,
    ValidationError,
)
from admiro_backend.core.logging_config import request_id_var

logger = logging.getLogger("admiro.errors")

_STATUS_CODES = {
    400: "bad_request", 401: "unauthorized", 402: "SUBSCRIPTION_REQUIRED", 403: "forbidden", 404: "not_found",
    405: "method_not_allowed", 409: "conflict", 413: "payload_too_large",
    422: "validation_error", 429: "rate_limited", 500: "internal_error",
    503: "service_unavailable", 504: "timeout",
}


def error_response(status: int, message: str, code: str = None, extra: dict = None, headers=None) -> JSONResponse:
    body = {
        "success": False,
        "detail": message,
        "error": {"code": code or _STATUS_CODES.get(status, "error"), "message": message,
                  "request_id": request_id_var.get()},
    }
    if extra:
        body["error"].update(extra)
    return JSONResponse(status_code=status, content=body, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return error_response(exc.status_code, detail, headers=getattr(exc, "headers", None))

    @app.exception_handler(HTTPException)
    async def _fastapi_http(request: Request, exc: HTTPException):
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return error_response(exc.status_code, detail, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        errors = [
            {"field": ".".join(str(p) for p in e.get("loc", [])[1:]),
             "message": str(e.get("msg", "")).removeprefix("Value error, ")}
            for e in exc.errors()
        ]
        first = errors[0]["message"] if errors else "Invalid request."
        field = errors[0]["field"] if errors else ""
        message = f"{field}: {first}" if field else first
        return error_response(422, message, extra={"fields": errors})

    @app.exception_handler(AuthenticationError)
    async def _authn(request: Request, exc: AuthenticationError):
        return error_response(401, exc.message, headers={"WWW-Authenticate": "Bearer"})

    @app.exception_handler(AuthorizationError)
    async def _authz(request: Request, exc: AuthorizationError):
        return error_response(403, exc.message)

    @app.exception_handler(SubscriptionRequiredError)
    async def _payment_required(request: Request, exc: SubscriptionRequiredError):
        # Machine-readable code so web/mobile clients can route straight to the paywall.
        return error_response(402, exc.message, code=SubscriptionRequiredError.code,
                              extra={"paywall": "/subscribe"})

    @app.exception_handler(PayloadTooLargeError)
    async def _too_large(request: Request, exc: PayloadTooLargeError):
        return error_response(413, exc.message)

    @app.exception_handler(ServiceUnavailableError)
    async def _unavailable(request: Request, exc: ServiceUnavailableError):
        return error_response(503, exc.message, code=exc.code)

    @app.exception_handler(EntityNotFoundError)
    async def _not_found(request: Request, exc: EntityNotFoundError):
        return error_response(404, exc.message)

    @app.exception_handler(ConflictError)
    async def _conflict(request: Request, exc: ConflictError):
        return error_response(409, exc.message, code=getattr(exc, "code", None))

    @app.exception_handler(ValidationError)
    async def _domain_validation(request: Request, exc: ValidationError):
        return error_response(400, exc.message)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return error_response(500, "An internal error occurred. Please try again later.")
