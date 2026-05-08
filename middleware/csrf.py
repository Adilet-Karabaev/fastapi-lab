from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware


class CSRFProtectionMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in {"POST", "PUT", "DELETE", "PATCH"}:
            csrf_cookie = request.cookies.get("csrf_token")
            csrf_header = request.headers.get("X-CSRF-Token")
            if not csrf_cookie or csrf_cookie != csrf_header:
                raise HTTPException(status_code=403, detail="CSRF token missing or invalid")
        return await call_next(request)
