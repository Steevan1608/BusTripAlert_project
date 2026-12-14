"""DRF serializers for Operator registration, profile ownership, and approval workflows."""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import User, phone_number_validator
from apps.operators.models import OperatorProfile


class OperatorProfileSerializer(serializers.ModelSerializer):
    """Serializer for OperatorProfile with strict read-only approval fields."""

    user_id = serializers.IntegerField(source='user.id', read_only=True)
    owner_name = serializers.CharField(source='user.name', read_only=True)
    owner_email = serializers.EmailField(source='user.email', read_only=True)
    approval_status_display = serializers.CharField(
        source='get_approval_status_display',
        read_only=True,
    )

    class Meta:
        model = OperatorProfile
        fields = (
            'id',
            'user_id',
            'owner_name',
            'owner_email',
            'company_name',
            'license_number',
            'contact_phone',
            'headquarters_address',
            'approval_status',
            'approval_status_display',
            'rejection_reason',
            'reviewed_by',
            'reviewed_at',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'user_id',
            'owner_name',
            'owner_email',
            'approval_status',
            'approval_status_display',
            'rejection_reason',
            'reviewed_by',
            'reviewed_at',
            'created_at',
            'updated_at',
        )

    def validate_company_name(self, value: str) -> str:
        cleaned = (value or '').strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Company name must be at least 2 characters.')
        return cleaned

    def validate_license_number(self, value: str) -> str:
        cleaned = (value or '').strip().upper()
        if len(cleaned) < 3:
            raise serializers.ValidationError('License number must be at least 3 characters.')
        qs = OperatorProfile.objects.filter(license_number__iexact=cleaned)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('An operator with this license number is already registered.')
        return cleaned

    def validate_contact_phone(self, value: str) -> str:
        cleaned = (value or '').strip()
        if cleaned:
            try:
                phone_number_validator(cleaned)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.messages) from exc
        return cleaned

    def validate(self, attrs):
        for protected_field in ('approval_status', 'rejection_reason', 'reviewed_by', 'reviewed_at', 'user'):
            if protected_field in self.initial_data:
                raise serializers.ValidationError(
                    {protected_field: f'Operators cannot directly modify {protected_field}.'}
                )
        return attrs


class OperatorRegistrationSerializer(serializers.Serializer):
    """Atomic registration creating an OPERATOR user and a PENDING OperatorProfile."""

    name = serializers.CharField(max_length=150, min_length=2)
    email = serializers.EmailField(max_length=254)
    phone_number = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        default='',
    )
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)
    company_name = serializers.CharField(max_length=180, min_length=2)
    license_number = serializers.CharField(max_length=80, min_length=3)
    contact_phone = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        default='',
    )
    headquarters_address = serializers.CharField(
        max_length=300,
        required=False,
        allow_blank=True,
        default='',
    )

    def validate_name(self, value: str) -> str:
        cleaned = (value or '').strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Full name must be at least 2 characters.')
        return cleaned

    def validate_email(self, value: str) -> str:
        normalized = User.objects.normalize_email(value).strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError('An account with this email address already exists.')
        return normalized

    def _validate_phone(self, value: str) -> str:
        cleaned = (value or '').strip()
        if cleaned:
            try:
                phone_number_validator(cleaned)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.messages) from exc
        return cleaned

    def validate_phone_number(self, value: str) -> str:
        return self._validate_phone(value)

    def validate_contact_phone(self, value: str) -> str:
        return self._validate_phone(value)

    def validate_company_name(self, value: str) -> str:
        cleaned = (value or '').strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Company name must be at least 2 characters.')
        return cleaned

    def validate_license_number(self, value: str) -> str:
        cleaned = (value or '').strip().upper()
        if len(cleaned) < 3:
            raise serializers.ValidationError('License number must be at least 3 characters.')
        if OperatorProfile.objects.filter(license_number__iexact=cleaned).exists():
            raise serializers.ValidationError('An operator with this license number is already registered.')
        return cleaned

    def validate(self, attrs):
        requested_role = self.initial_data.get('role')
        if requested_role and str(requested_role).upper() != User.Role.OPERATOR:
            raise serializers.ValidationError(
                {'role': 'Operator registration only creates OPERATOR accounts.'}
            )
        if self.initial_data.get('is_staff') or self.initial_data.get('is_superuser'):
            raise serializers.ValidationError(
                {'detail': 'Administrative privileges cannot be requested during registration.'}
            )
        if 'approval_status' in self.initial_data:
            raise serializers.ValidationError(
                {'approval_status': 'Operator approval status cannot be self-assigned.'}
            )

        password = attrs.get('password')
        confirm_password = attrs.get('confirm_password')
        if password != confirm_password:
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})

        candidate = User(
            name=attrs.get('name', ''),
            email=attrs.get('email', ''),
            phone_number=attrs.get('phone_number', ''),
            role=User.Role.OPERATOR,
        )
        try:
            validate_password(password, user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)}) from exc

        return attrs

    def create(self, validated_data):
        validated_data.pop('confirm_password', None)
        phone_number = validated_data.get('phone_number', '')
        contact_phone = validated_data.get('contact_phone') or phone_number

        with transaction.atomic():
            user = User.objects.create_user(
                email=validated_data['email'],
                password=validated_data['password'],
                name=validated_data['name'],
                phone_number=phone_number,
                role=User.Role.OPERATOR,
            )
            OperatorProfile.objects.create(
                user=user,
                company_name=validated_data['company_name'],
                license_number=validated_data['license_number'],
                contact_phone=contact_phone,
                headquarters_address=(validated_data.get('headquarters_address') or '').strip(),
                approval_status=OperatorProfile.ApprovalStatus.PENDING,
            )
        return user


class OperatorRejectionSerializer(serializers.Serializer):
    """Serializer for administrator operator rejection notes."""

    reason = serializers.CharField(
        max_length=1000,
        required=False,
        allow_blank=True,
        default='Application did not meet verification requirements.',
    )

    def validate_reason(self, value: str) -> str:
        cleaned = (value or '').strip()
        return cleaned or 'Application did not meet verification requirements.'
