"""Django Admin registration for BusTripAlert operator profiles."""

from django.contrib import admin
from django.utils import timezone

from apps.operators.models import OperatorProfile


@admin.register(OperatorProfile)
class OperatorProfileAdmin(admin.ModelAdmin):
    """Admin interface for inspecting and approving/rejecting operator profiles."""

    list_display = (
        'id',
        'company_name',
        'license_number',
        'user',
        'approval_status',
        'reviewed_at',
        'created_at',
    )
    list_display_links = ('id', 'company_name')
    list_filter = ('approval_status', 'created_at')
    search_fields = ('company_name', 'license_number', 'user__email', 'user__name')
    readonly_fields = ('created_at', 'updated_at', 'reviewed_at', 'reviewed_by')
    actions = ('approve_selected_operators', 'reject_selected_operators')

    @admin.action(description='Approve selected operator profiles')
    def approve_selected_operators(self, request, queryset):
        queryset.update(
            approval_status=OperatorProfile.ApprovalStatus.APPROVED,
            rejection_reason='',
            reviewed_by=request.user,
            reviewed_at=timezone.now(),
        )

    @admin.action(description='Reject selected operator profiles')
    def reject_selected_operators(self, request, queryset):
        queryset.update(
            approval_status=OperatorProfile.ApprovalStatus.REJECTED,
            reviewed_by=request.user,
            reviewed_at=timezone.now(),
        )
