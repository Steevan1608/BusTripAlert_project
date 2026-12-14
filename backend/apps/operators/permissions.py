"""Object ownership and approval-gate DRF permissions for bus operators."""

from rest_framework.permissions import BasePermission

from apps.operators.models import OperatorProfile


class IsOperatorProfileOwner(BasePermission):
    """Allow access to an OperatorProfile strictly to its owner or an ADMIN."""

    message = 'You do not have permission to access another operator profile.'

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and (request.user.is_operator or request.user.is_admin_role)
        )

    def has_object_permission(self, request, view, obj) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_admin_role:
            return True
        return request.user.is_operator and getattr(obj, 'user_id', None) == request.user.id


class IsApprovedOperator(BasePermission):
    """Allow operational actions only for OPERATOR users whose OperatorProfile is APPROVED."""

    message = 'Your operator account is pending administrator approval.'

    def has_permission(self, request, view) -> bool:
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated or not user.is_active or not user.is_operator:
            self.message = 'An active operator account is required.'
            return False

        profile = OperatorProfile.objects.filter(user_id=user.id).first()
        if profile is None:
            self.message = 'Operator profile is incomplete. Please create your company profile first.'
            return False

        if profile.approval_status == OperatorProfile.ApprovalStatus.PENDING:
            self.message = 'Your operator account is pending administrator approval.'
            return False
        if profile.approval_status == OperatorProfile.ApprovalStatus.REJECTED:
            self.message = 'Your operator application was rejected by an administrator.'
            return False
        if profile.approval_status == OperatorProfile.ApprovalStatus.SUSPENDED:
            self.message = 'Your operator account is currently suspended.'
            return False

        return profile.approval_status == OperatorProfile.ApprovalStatus.APPROVED
