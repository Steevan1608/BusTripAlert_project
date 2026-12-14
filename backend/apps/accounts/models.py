"""Custom User model and role definitions for BusTripAlert."""

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from apps.accounts.managers import UserManager

phone_number_validator = RegexValidator(
    regex=r'^\+?[0-9\s\-]{7,18}$',
    message='Enter a valid phone number (7 to 18 digits, optional leading +).',
)


class User(AbstractBaseUser, PermissionsMixin):
    """Custom authentication user model for BusTripAlert using email login."""

    class Role(models.TextChoices):
        PASSENGER = 'PASSENGER', 'Passenger'
        OPERATOR = 'OPERATOR', 'Operator'
        ADMIN = 'ADMIN', 'Admin'
        DEMO = 'DEMO', 'Demo'

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(
        max_length=150,
        blank=True,
        default='',
        verbose_name='Full Name',
    )
    email = models.EmailField(
        max_length=254,
        unique=True,
        db_index=True,
        verbose_name='Email Address',
    )
    phone_number = models.CharField(
        max_length=20,
        blank=True,
        default='',
        validators=[phone_number_validator],
        verbose_name='Phone Number',
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.PASSENGER,
        db_index=True,
        verbose_name='Role',
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='Active',
    )
    is_staff = models.BooleanField(
        default=False,
        verbose_name='Staff Status',
    )
    is_superuser = models.BooleanField(
        default=False,
        verbose_name='Superuser Status',
    )
    date_joined = models.DateTimeField(
        default=timezone.now,
        verbose_name='Date Joined',
    )
    last_login = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Last Login',
    )

    objects = UserManager()

    USERNAME_FIELD = 'email'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = ['name']

    class Meta:
        db_table = 'accounts_user'
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['-date_joined']
        indexes = [
            models.Index(fields=['role', 'is_active'], name='idx_accounts_user_role_active'),
        ]

    def __str__(self) -> str:
        display_name = self.name or self.email
        return f'{display_name} ({self.email})'

    def clean(self) -> None:
        """Normalize email address and clean whitespace before validation."""
        super().clean()
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email).strip().lower()
        if self.name:
            self.name = self.name.strip()
        if self.phone_number:
            self.phone_number = self.phone_number.strip()

    def save(self, *args, **kwargs):
        """Ensure normalized lowercase email before persisting."""
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email).strip().lower()
        super().save(*args, **kwargs)

    def get_full_name(self) -> str:
        """Return the user's full name or email fallback."""
        return self.name or self.email

    def get_short_name(self) -> str:
        """Return the first name token or email fallback."""
        if self.name:
            return self.name.split()[0]
        return self.email

    @property
    def is_passenger(self) -> bool:
        """Return True when the user has the PASSENGER role."""
        return self.role == self.Role.PASSENGER

    @property
    def is_operator(self) -> bool:
        """Return True when the user has the OPERATOR role."""
        return self.role == self.Role.OPERATOR

    @property
    def is_admin_role(self) -> bool:
        """Return True when the user has ADMIN role or superuser privileges."""
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_demo_role(self) -> bool:
        """Return True when the user has the internal DEMO role."""
        return self.role == self.Role.DEMO

    def get_dashboard_url_name(self) -> str:
        """Return the named URL route for this user's role dashboard."""
        if self.is_admin_role:
            return 'accounts:admin_dashboard'
        if self.is_operator:
            return 'accounts:operator_dashboard'
        if self.is_demo_role:
            return 'demo:dashboard'
        return 'accounts:passenger_dashboard'
