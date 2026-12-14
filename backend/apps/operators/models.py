"""Operator profile and verification status models for BusTripAlert."""

from django.conf import settings
from django.db import models

from apps.accounts.models import phone_number_validator


class OperatorProfile(models.Model):
    """Company and verification profile linked 1:1 with an OPERATOR user account."""

    class ApprovalStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        SUSPENDED = 'SUSPENDED', 'Suspended'

    id = models.BigAutoField(primary_key=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='operator_profile',
        verbose_name='Operator User',
    )
    company_name = models.CharField(
        max_length=180,
        verbose_name='Company Name',
    )
    license_number = models.CharField(
        max_length=80,
        unique=True,
        db_index=True,
        verbose_name='Transport License Number',
    )
    contact_phone = models.CharField(
        max_length=20,
        blank=True,
        default='',
        validators=[phone_number_validator],
        verbose_name='Support Phone',
    )
    headquarters_address = models.CharField(
        max_length=300,
        blank=True,
        default='',
        verbose_name='Headquarters Address',
    )
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
        db_index=True,
        verbose_name='Approval Status',
    )
    rejection_reason = models.TextField(
        blank=True,
        default='',
        verbose_name='Rejection Reason',
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='reviewed_operator_profiles',
        verbose_name='Reviewed By',
    )
    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Reviewed At',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'operators_operator_profile'
        verbose_name = 'Operator Profile'
        verbose_name_plural = 'Operator Profiles'
        ordering = ['-created_at']
        indexes = [
            models.Index(
                fields=['approval_status', 'created_at'],
                name='idx_op_profile_status_created',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.company_name} ({self.get_approval_status_display()})'

    @property
    def is_approved(self) -> bool:
        """Return True when an administrator has approved this operator."""
        return self.approval_status == self.ApprovalStatus.APPROVED

    @property
    def is_pending(self) -> bool:
        """Return True while the operator awaits administrative approval."""
        return self.approval_status == self.ApprovalStatus.PENDING
