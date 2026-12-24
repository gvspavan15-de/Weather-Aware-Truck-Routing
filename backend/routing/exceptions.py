from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def clean_exception_handler(exc, context):
    """Return consistent, human-readable JSON errors without ugly HTML tracebacks."""
    response = exception_handler(exc, context)
    if response is not None:
        detail = response.data
        if isinstance(detail, dict) and "detail" in detail:
            message = str(detail["detail"])
        elif isinstance(detail, dict):
            parts = []
            for key, val in detail.items():
                val_str = ", ".join(str(v) for v in val) if isinstance(val, list) else str(val)
                parts.append(f"{key}: {val_str}")
            message = "; ".join(parts)
        else:
            message = str(detail)
        response.data = {
            "ok": False,
            "error": message,
            "status_code": response.status_code,
        }
        return response

    return Response(
        {
            "ok": False,
            "error": "An unexpected server error occurred. Please try again.",
            "detail": str(exc),
            "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
