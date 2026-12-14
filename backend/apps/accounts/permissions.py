"""Centralized Role-Based Access Control (RBAC) decorators and DRF permissions."""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render
from rest_framework.permissions import BasePermission

from apps.accounts.models import User


def _user_has_allowed_role(user, allowed_roles: tuple[str, ...]) -> bool:
    """Return True if an authenticated active user holds one of allowed_roles."""
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if User.Role.ADMIN in allowed_roles and user.is_superuser:
        return True
    return user.role in allowed_roles


def role_required(*allowed_roles: str):
    """Enforce server-side role authorization on Django function views.

    - Unauthenticated users are redirected to LOGIN_URL with `next`.
    - Authenticated users without an authorized role receive HTTP 403.
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())

            if not _user_has_allowed_role(request.user, allowed_roles):
                return render(
                    request,
                    '403.html',
                    {
                        'reason': (
                            'You do not have permission to access this resource with '
                            f'your {request.user.get_role_display()} account.'
                        )
                    },
                    status=403,
                )
            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator


def passenger_required(view_func):
    """Restrict a Django view strictly to authenticated PASSENGER users."""
    return role_required(User.Role.PASSENGER)(view_func)


def operator_required(view_func):
    """Restrict a Django view strictly to authenticated OPERATOR users."""
    return role_required(User.Role.OPERATOR)(view_func)


def admin_required(view_func):
    """Restrict a Django view strictly to authenticated ADMIN / superuser users."""
    return role_required(User.Role.ADMIN)(view_func)


def demo_required(view_func):
    """Restrict a Django view to authenticated DEMO or ADMIN users."""
    return role_required(User.Role.DEMO, User.Role.ADMIN)(view_func)


class HasRequiredRole(BasePermission):
    """DRF permission checking `view.allowed_roles` or subclass `allowed_roles`."""

    allowed_roles: tuple[str, ...] = ()
    message = 'You do not have the required role to perform this action.'

    def has_permission(self, request, view) -> bool:
        roles = tuple(getattr(view, 'allowed_roles', self.allowed_roles))
        if not roles:
            return bool(request.user and request.user.is_authenticated and request.user.is_active)
        return _user_has_allowed_role(request.user, roles)


class IsPassenger(HasRequiredRole):
    """DRF permission granting access strictly to PASSENGER accounts."""

    allowed_roles = (User.Role.PASSENGER,)
    message = 'Passenger role is required for this endpoint.'


class IsOperator(HasRequiredRole):
    """DRF permission granting access strictly to OPERATOR accounts."""

    allowed_roles = (User.Role.OPERATOR,)
    message = 'Operator role is required for this endpoint.'


class IsAdminRole(HasRequiredRole):
    """DRF permission granting access strictly to ADMIN / superuser accounts."""

    allowed_roles = (User.Role.ADMIN,)
    message = 'Administrator privileges are required for this endpoint.'


class IsDemoUser(HasRequiredRole):
    """DRF permission granting access strictly to internal DEMO accounts."""

    allowed_roles = (User.Role.DEMO,)
    message = 'Internal demo role is required for this endpoint.'


class IsDemoOrAdmin(HasRequiredRole):
    """DRF permission granting access to internal DEMO or ADMIN accounts."""

    allowed_roles = (User.Role.DEMO, User.Role.ADMIN)
    message = 'Internal demo or administrator privileges are required for this endpoint.'


class IsOwnerOrAdmin(BasePermission):
    """DRF object-level permission allowing object owners or ADMIN users."""

    message = 'You may only access your own resources.'

    def has_object_permission(self, request, view, obj) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_admin_role:
            return True
        if obj == request.user:
            return True
        return getattr(obj, 'user', None) == request.user
