"""DRF serializers for BusTripAlert authentication and profile APIs."""

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User, phone_number_validator


def issue_jwt_tokens_for_user(user: User) -> dict[str, str]:
    """Generate signed JWT access and refresh tokens containing role claims."""
    refresh = RefreshToken.for_user(user)
    refresh['email'] = user.email
    refresh['role'] = user.role
    refresh['name'] = user.name
    refresh['is_demo'] = user.role == User.Role.DEMO
    return {
        'access': str(refresh.access_token),
        'refresh': str(refresh),
    }


class UserPublicSerializer(serializers.ModelSerializer):
    """Safe read-only user representation excluding password hashes and internal flags."""

    role_display = serializers.CharField(source='get_role_display', read_only=True)
    operator_profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'name',
            'email',
            'phone_number',
            'role',
            'role_display',
            'operator_profile',
            'is_active',
            'date_joined',
            'last_login',
        )
        read_only_fields = fields

    def get_operator_profile(self, obj):
        profile = getattr(obj, 'operator_profile', None)
        if profile is None:
            return None
        return {
            'id': profile.id,
            'company_name': profile.company_name,
            'license_number': profile.license_number,
            'contact_phone': profile.contact_phone,
            'headquarters_address': profile.headquarters_address,
            'approval_status': profile.approval_status,
            'rejection_reason': profile.rejection_reason,
            'reviewed_at': profile.reviewed_at.isoformat() if profile.reviewed_at else None,
        }


class PassengerRegisterSerializer(serializers.Serializer):
    """Serializer for public passenger account registration."""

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

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Full name must be at least 2 characters.')
        return cleaned

    def validate_email(self, value: str) -> str:
        normalized = User.objects.normalize_email(value).strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError('An account with this email address already exists.')
        return normalized

    def validate_phone_number(self, value: str) -> str:
        cleaned = (value or '').strip()
        if cleaned:
            try:
                phone_number_validator(cleaned)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.messages) from exc
        return cleaned

    def validate(self, attrs):
        # Reject explicit privilege escalation attempts during public registration
        requested_role = self.initial_data.get('role')
        if requested_role and str(requested_role).upper() != User.Role.PASSENGER:
            raise serializers.ValidationError(
                {'role': 'Unauthorized role assignment is not permitted during registration.'}
            )
        if self.initial_data.get('is_staff') or self.initial_data.get('is_superuser'):
            raise serializers.ValidationError(
                {'detail': 'Administrative privileges cannot be requested during registration.'}
            )

        password = attrs.get('password')
        confirm_password = attrs.get('confirm_password')
        if password != confirm_password:
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})

        candidate = User(
            name=attrs.get('name', ''),
            email=attrs.get('email', ''),
            phone_number=attrs.get('phone_number', ''),
        )
        try:
            validate_password(password, user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)}) from exc

        return attrs

    def create(self, validated_data):
        validated_data.pop('confirm_password', None)
        return User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            name=validated_data['name'],
            phone_number=validated_data.get('phone_number', ''),
            role=User.Role.PASSENGER,
        )


class LoginSerializer(serializers.Serializer):
    """Serializer validating email and password credentials for session API login."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        request = self.context.get('request')
        email = User.objects.normalize_email(attrs['email']).strip().lower()
        password = attrs['password']
        attrs['email'] = email

        matched_user = User.objects.filter(email__iexact=email).first()
        if matched_user is None or not matched_user.check_password(password):
            raise serializers.ValidationError(
                {'non_field_errors': ['Invalid email address or password.']}
            )

        if not matched_user.is_active:
            raise serializers.ValidationError(
                {'non_field_errors': ['This account is inactive. Please contact an administrator.']},
                code='inactive',
            )

        user = authenticate(request=request, username=matched_user.email, password=password)
        if user is None:
            raise serializers.ValidationError(
                {'non_field_errors': ['Authentication failed with provided credentials.']}
            )

        attrs['user'] = user
        return attrs


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer allowing authenticated users to update name and phone_number only."""

    role_display = serializers.CharField(source='get_role_display', read_only=True)

    class Meta:
        model = User
        fields = (
            'id',
            'name',
            'email',
            'phone_number',
            'role',
            'role_display',
            'is_active',
            'date_joined',
            'last_login',
        )
        read_only_fields = (
            'id',
            'email',
            'role',
            'role_display',
            'is_active',
            'date_joined',
            'last_login',
        )

    def validate_name(self, value: str) -> str:
        cleaned = (value or '').strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Full name must be at least 2 characters.')
        return cleaned

    def validate_phone_number(self, value: str) -> str:
        cleaned = (value or '').strip()
        if cleaned:
            try:
                phone_number_validator(cleaned)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.messages) from exc
        return cleaned

    def validate(self, attrs):
        for restricted_field in ('role', 'is_active', 'is_staff', 'is_superuser'):
            if restricted_field in self.initial_data:
                raise serializers.ValidationError(
                    {restricted_field: f'You are not allowed to modify {restricted_field}.'}
                )
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer verifying current password and validating new password update."""

    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value: str) -> str:
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'New passwords do not match.'})

        user = self.context['request'].user
        try:
            validate_password(attrs['new_password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)}) from exc

        return attrs


class ProtectedDemoLoginSerializer(serializers.Serializer):
    """Validate internal demo account credentials restricted to DEMO or ADMIN roles."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        request = self.context.get('request')
        email = User.objects.normalize_email(attrs['email']).strip().lower()
        password = attrs['password']
        attrs['email'] = email

        matched_user = User.objects.filter(email__iexact=email).first()
        if matched_user is None or not matched_user.check_password(password):
            raise serializers.ValidationError(
                {'non_field_errors': ['Invalid internal demo email or password.']}
            )

        if not matched_user.is_active:
            raise serializers.ValidationError(
                {'non_field_errors': ['This account is inactive.']},
                code='inactive',
            )

        if matched_user.role not in (User.Role.DEMO, User.Role.ADMIN) and not matched_user.is_superuser:
            raise serializers.ValidationError(
                {'non_field_errors': ['Account does not hold internal DEMO or ADMIN privileges.']},
                code='role_denied',
            )

        user = authenticate(request=request, username=matched_user.email, password=password)
        if user is None:
            raise serializers.ValidationError(
                {'non_field_errors': ['Authentication failed with provided credentials.']}
            )

        attrs['user'] = user
        return attrs
