from typing import Any
from .models import AuditLog


def _get_client_ip(request) -> str | None:
    if request is None:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_action(
    user: Any,
    action: str,
    instance: Any = None,
    model_name: str = "",
    object_id: str = "",
    details: dict | None = None,
    request: Any = None,
) -> AuditLog:
    """Create an immutable AuditLog entry."""
    if instance is not None:
        model_name = model_name or instance.__class__.__name__
        object_id = object_id or str(getattr(instance, "pk", ""))
    actor = user if getattr(user, "is_authenticated", False) else None
    return AuditLog.objects.create(
        user=actor,
        action=action,
        model_name=model_name,
        object_id=object_id,
        details=details or {},
        ip_address=_get_client_ip(request),
    )
