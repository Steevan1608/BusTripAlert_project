"""Custom user manager for BusTripAlert authentication."""

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email


class UserManager(BaseUserManager):
    """Manager for custom User model using email as the unique login identifier."""

    use_in_migrations = True

    def _normalize_and_validate_email(self, email: str) -> str:
        """Normalize email casing and validate email syntax."""
        if not email or not isinstance(email, str):
            raise ValueError('An email address must be provided.')
        normalized = self.normalize_email(email).strip().lower()
        try:
            validate_email(normalized)
        except ValidationError as exc:
            raise ValueError('Enter a valid email address.') from exc
        return normalized

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        """Create and save a standard User with hashed password and validated fields.

        Defaults to PASSENGER role and non-privileged flags unless explicitly
        supplied by trusted internal code or admin workflows.
        """
        normalized_email = self._normalize_and_validate_email(email)

        name = (extra_fields.pop('name', '') or '').strip()
        phone_number = (extra_fields.pop('phone_number', '') or '').strip()

        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)

        role = extra_fields.pop('role', self.model.Role.PASSENGER)
        if role not in self.model.Role.values:
            raise ValueError(f'Invalid user role: {role!r}.')

        # Enforce privilege separation: create_user must not silently create superusers.
        if extra_fields.get('is_superuser'):
            raise ValueError('Use create_superuser() to create a superuser account.')

        user = self.model(
            email=normalized_email,
            name=name,
            phone_number=phone_number,
            role=role,
            **extra_fields,
        )

        if password:
            validate_password(password, user=user)
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.full_clean(exclude=['password'])
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        """Create and save an administrative superuser account."""
        if not password:
            raise ValueError('Superuser accounts must have a password.')

        normalized_email = self._normalize_and_validate_email(email)
        name = (extra_fields.pop('name', '') or '').strip()
        if not name:
            raise ValueError('Superuser accounts must have a full name.')

        phone_number = (extra_fields.pop('phone_number', '') or '').strip()

        extra_fields['is_staff'] = True
        extra_fields['is_superuser'] = True
        extra_fields['is_active'] = True
        extra_fields['role'] = self.model.Role.ADMIN

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        user = self.model(
            email=normalized_email,
            name=name,
            phone_number=phone_number,
            **extra_fields,
        )
        validate_password(password, user=user)
        user.set_password(password)
        user.full_clean(exclude=['password'])
        user.save(using=self._db)
        return user
