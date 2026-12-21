"""One error envelope for every 4xx/5xx response:

    {"error": {"code": "machine_code", "message": "Human text",
               "fields": {"field": ["problem"]}, "request_id": "…"}}

Clients localise by `code`; `message` is English developer text. Validation problems list fields by name.
"""

import logging
import uuid
from contextvars import ContextVar
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("heloyu.errors")
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class ErrorBody(BaseModel):
    code: str
    message: str
    fields: dict[str, list[str]] | None = None
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class AppError(Exception):
    """A deliberate, client-facing error. Raise it from services and routers."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        fields: dict[str, list[str]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.fields = fields
        self.headers = headers


def not_found(what: str = "resource") -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, "not_found", f"The {what} was not found.")


def forbidden(code: str = "forbidden", message: str = "You may not do this.") -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, code, message)


def unauthorized(code: str = "unauthenticated", message: str = "Sign in again.") -> AppError:
    return AppError(status.HTTP_401_UNAUTHORIZED, code, message, headers={"WWW-Authenticate": "Bearer"})


def conflict(code: str, message: str) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, code, message)


def invalid(fields: dict[str, list[str]], message: str = "Some fields need attention.") -> AppError:
    return AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "validation_failed", message, fields=fields)


def _envelope(
    status_code: int,
    code: str,
    message: str,
    fields: dict[str, list[str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(code=code, message=message, fields=fields, request_id=request_id_var.get())
    )
    return JSONResponse(body.model_dump(exclude_none=True), status_code=status_code, headers=headers)


_HTTP_CODES = {
    400: "bad_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    429: "rate_limited",
}


def _field_name(location: tuple[Any, ...]) -> str:
    parts = [str(part) for part in location if part not in {"body", "query", "path", "header"}]
    return ".".join(parts) or "request"


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, error: AppError) -> JSONResponse:
        return _envelope(error.status_code, error.code, error.message, error.fields, error.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, error: RequestValidationError) -> JSONResponse:
        fields: dict[str, list[str]] = {}
        for problem in error.errors():
            # Never echo submitted values (they may be passwords); the type is enough for clients.
            fields.setdefault(_field_name(tuple(problem.get("loc", ()))), []).append(str(problem["type"]))
        return _envelope(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "validation_failed", "Some fields need attention.", fields
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, error: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(error.status_code, "error")
        message = error.detail if isinstance(error.detail, str) else code
        return _envelope(error.status_code, code, message, headers=getattr(error, "headers", None))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, error: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=error)
        return _envelope(500, "internal_error", "Something went wrong on our side.")


class RequestIdMiddleware:
    """Gives every request an id (or keeps a well-formed incoming X-Request-ID) and returns it."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope.get("headers") or []).get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming if _well_formed(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", [])
                message["headers"].append((b"x-request-id", request_id.encode()))
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            request_id_var.reset(token)


def _well_formed(value: str) -> bool:
    return 8 <= len(value) <= 64 and all(ch.isalnum() or ch in "-_" for ch in value)
