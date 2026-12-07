from functools import wraps
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission


def user_has_any_role(user, roles) -> bool:
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.is_super_admin:
        return True
    return user.role in roles


def role_required(*roles):
    """Function-based view decorator enforcing backend RBAC."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login

                return redirect_to_login(request.get_full_path())
            if not user_has_any_role(request.user, roles):
                raise PermissionDenied("You do not have permission to perform this action.")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Class-based view mixin enforcing backend RBAC."""

    allowed_roles: tuple[str, ...] = ()

    def test_func(self) -> bool:
        return user_has_any_role(self.request.user, self.allowed_roles)


class HasRolePermission(BasePermission):
    """DRF permission class checking `view.allowed_roles`."""

    def has_permission(self, request, view) -> bool:
        allowed_roles = getattr(view, "allowed_roles", ())
        if not allowed_roles:
            return bool(request.user and request.user.is_authenticated)
        return user_has_any_role(request.user, allowed_roles)
