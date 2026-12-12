from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code, self.code, self.message = status_code, code, message


async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message, "request_id": getattr(request.state, "request_id", None)}})


async def unexpected_error_handler(request: Request, exc: Exception):
    request.app.logger.error("request.unhandled", extra={"request_id": getattr(request.state, "request_id", "unknown"), "error_type": type(exc).__name__})
    return JSONResponse(status_code=500, content={"error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred.", "request_id": getattr(request.state, "request_id", None)}})


async def http_error_handler(request: Request, exc):
    messages = {
        400: ("BAD_REQUEST", "The request could not be processed."),
        401: ("UNAUTHENTICATED", "Authentication required."),
        403: ("FORBIDDEN", "You do not have permission to perform this action."),
        404: ("NOT_FOUND", "Resource not found."),
        405: ("METHOD_NOT_ALLOWED", "This request method is not supported."),
        413: ("PAYLOAD_TOO_LARGE", "Request body is too large."),
        429: ("RATE_LIMITED", "Too many requests. Try again shortly."),
        503: ("SERVICE_UNAVAILABLE", "The service is temporarily unavailable."),
    }
    code, message = messages.get(exc.status_code, ("HTTP_ERROR", "The request could not be completed."))
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": code, "message": message, "request_id": getattr(request.state, "request_id", None)}})
