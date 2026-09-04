import base64
import hmac

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import settings

EXEMPT_PATHS = {"/health"}


class BasicAuthMiddleware(BaseHTTPMiddleware):
    """Gates every request (API routes and the /files document mount alike) behind
    one shared username/password from .env. This app has no user accounts, so
    this is a coarse "keep it off the open network" gate, not per-user access
    control - it exists because composed documents and reports hold real
    customer PII and were previously served with no protection at all.

    OPTIONS (CORS preflight) and /health are exempt: they carry no PII and a
    preflight request never carries credentials, so gating it would break CORS
    entirely rather than protect anything."""

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS" or request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        if not settings.app_auth_password:
            # No password configured - leave auth off rather than locking everyone
            # out by surprise (matches this app's original no-auth default).
            return await call_next(request)

        username, password = "", ""
        header = request.headers.get("authorization", "")
        if header.startswith("Basic "):
            try:
                decoded = base64.b64decode(header[6:]).decode("utf-8")
                username, _, password = decoded.partition(":")
            except (ValueError, UnicodeDecodeError):
                pass

        valid = hmac.compare_digest(username, settings.app_auth_username) and hmac.compare_digest(
            password, settings.app_auth_password
        )
        if valid:
            return await call_next(request)

        return Response(
            status_code=401,
            content="Authentication required",
            headers={"WWW-Authenticate": 'Basic realm="AI CCM"'},
        )
