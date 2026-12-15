"""Django REST Framework authentication, JWT token, demo login, and user management API views."""

import hmac

from django.conf import settings
from django.contrib.auth import login, logout, update_session_auth_hash
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.accounts.permissions import IsAdminRole
from apps.accounts.rate_limit import (
    clear_failed_logins,
    is_login_rate_limited,
    record_failed_login,
)
from apps.accounts.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    PassengerRegisterSerializer,
    ProfileUpdateSerializer,
    ProtectedDemoLoginSerializer,
    UserPublicSerializer,
    issue_jwt_tokens_for_user,
)


def api_success(message: str, data=None, status_code: int = status.HTTP_200_OK) -> Response:
    """Return a consistent JSON success envelope."""
    payload = {
        'success': True,
        'message': message,
        'data': data if data is not None else {},
    }
    return Response(payload, status=status_code)


def api_error(message: str, errors=None, status_code: int = status.HTTP_400_BAD_REQUEST) -> Response:
    """Return a consistent JSON error envelope."""
    payload = {
        'success': False,
        'message': message,
        'errors': errors if errors is not None else {},
    }
    return Response(payload, status=status_code)


def custom_api_exception_handler(exc, context):
    """Wrap DRF framework exceptions into the standard JSON error envelope."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    detail_msg = 'Request could not be processed.'
    if isinstance(response.data, dict) and 'detail' in response.data:
        detail_msg = str(response.data['detail'])

    response.data = {
        'success': False,
        'message': detail_msg,
        'errors': response.data,
    }
    return response


def _build_auth_payload(user: User) -> dict:
    """Build unified user, JWT token pair, and dashboard route response data."""
    tokens = issue_jwt_tokens_for_user(user)
    return {
        'user': UserPublicSerializer(user).data,
        'dashboard_url': reverse(user.get_dashboard_url_name()),
        'access': tokens['access'],
        'refresh': tokens['refresh'],
        'tokens': tokens,
    }


def _authenticate_email_login(request, serializer_cls=LoginSerializer):
    """Shared rate-limited credential validation for login and JWT token views."""
    raw_email = (request.data.get('email') or '').strip().lower()
    is_limited, retry_seconds = is_login_rate_limited(request, raw_email)
    if is_limited:
        return None, api_error(
            message='Too many failed login attempts. Please try again later.',
            errors={'retry_after_seconds': retry_seconds},
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    serializer = serializer_cls(data=request.data, context={'request': request})
    if not serializer.is_valid():
        record_failed_login(request, raw_email)
        error_codes = serializer.errors.get('non_field_errors', [])
        is_forbidden = any(
            getattr(err, 'code', '') in ('inactive', 'role_denied') for err in error_codes
        )
        http_status = status.HTTP_403_FORBIDDEN if is_forbidden else status.HTTP_401_UNAUTHORIZED
        return None, api_error(
            message='Authentication failed.',
            errors=serializer.errors,
            status_code=http_status,
        )

    user = serializer.validated_data['user']
    clear_failed_logins(request, user.email)
    return user, None


class RegisterAPIView(APIView):
    """POST /api/accounts/register/ — Register a new PASSENGER account."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PassengerRegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return api_error(
                message='Registration failed. Please check the submitted fields.',
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.save()
        return api_success(
            message='Passenger registration successful.',
            data={'user': UserPublicSerializer(user).data},
            status_code=status.HTTP_201_CREATED,
        )


class LoginAPIView(APIView):
    """POST /api/accounts/login/ — Authenticate by email/password, set session, and issue JWT."""

    permission_classes = [AllowAny]

    def post(self, request):
        user, error_response = _authenticate_email_login(request, LoginSerializer)
        if error_response is not None:
            return error_response

        login(request, user)
        return api_success(
            message='Login successful.',
            data=_build_auth_payload(user),
            status_code=status.HTTP_200_OK,
        )


class JWTTokenObtainAPIView(APIView):
    """POST /api/accounts/token/ — Issue JWT access and refresh tokens without mutating sessions."""

    permission_classes = [AllowAny]

    def post(self, request):
        user, error_response = _authenticate_email_login(request, LoginSerializer)
        if error_response is not None:
            return error_response

        return api_success(
            message='JWT token issued successfully.',
            data=_build_auth_payload(user),
            status_code=status.HTTP_200_OK,
        )


class JWTTokenRefreshAPIView(APIView):
    """POST /api/accounts/token/refresh/ — Rotate refresh token and return new JWT access token."""

    permission_classes = [AllowAny]

    def post(self, request):
        refresh_raw = request.data.get('refresh')
        if not refresh_raw:
            return api_error(
                message='Refresh token is required.',
                errors={'refresh': ['This field is required.']},
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token_obj = RefreshToken(refresh_raw)
            user_id = token_obj.get('user_id')
            user = User.objects.filter(pk=user_id, is_active=True).first()
            if user is None:
                return api_error(
                    message='Token belongs to an inactive or missing account.',
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )

            if request.user.is_authenticated and request.user.pk != user.pk:
                return api_error(
                    message='Refresh token does not belong to the authenticated account.',
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )

            serializer = TokenRefreshSerializer(data={'refresh': refresh_raw})
            serializer.is_valid(raise_exception=True)
        except (TokenError, InvalidToken) as exc:
            return api_error(
                message='Refresh token is invalid or expired.',
                errors={'detail': str(exc)},
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        validated = serializer.validated_data
        return api_success(
            message='Token refreshed successfully.',
            data={
                'access': validated['access'],
                'refresh': validated.get('refresh', refresh_raw),
            },
            status_code=status.HTTP_200_OK,
        )


class ProtectedDemoLoginAPIView(APIView):
    """POST /api/accounts/demo/login/ — Protected internal demo login issuing JWT tokens."""

    permission_classes = [AllowAny]

    def post(self, request):
        if not getattr(settings, 'DEMO_LOGIN_ENABLED', False):
            return api_error(
                message='Internal demo login is disabled in this environment.',
                status_code=status.HTTP_403_FORBIDDEN,
            )

        is_admin_caller = bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.is_admin_role
        )
        if not is_admin_caller:
            configured_key = (getattr(settings, 'INTERNAL_DEMO_LOGIN_KEY', '') or '').strip()
            provided_key = (
                request.headers.get('X-Demo-Internal-Key')
                or request.data.get('internal_key')
                or ''
            ).strip()
            if not configured_key or not provided_key or not hmac.compare_digest(
                provided_key, configured_key
            ):
                return api_error(
                    message='Valid internal demo access key is required.',
                    status_code=status.HTTP_403_FORBIDDEN,
                )

        user, error_response = _authenticate_email_login(request, ProtectedDemoLoginSerializer)
        if error_response is not None:
            return error_response

        payload = _build_auth_payload(user)
        payload['internal_demo'] = True
        payload['dashboard_url'] = reverse('demo:dashboard')
        return api_success(
            message='Protected internal demo login successful.',
            data=payload,
            status_code=status.HTTP_200_OK,
        )


class LogoutAPIView(APIView):
    """POST /api/accounts/logout/ — Clear session and blacklist supplied JWT refresh token."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh') if isinstance(request.data, dict) else None
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                if str(token.get('user_id')) == str(request.user.pk):
                    token.blacklist()
            except TokenError:
                pass
        logout(request)
        return api_success(
            message='Logout successful. Session and token state cleared.',
            status_code=status.HTTP_200_OK,
        )


class ProfileAPIView(APIView):
    """GET /api/accounts/profile/ — Return the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return api_success(
            message='Profile retrieved successfully.',
            data={'user': UserPublicSerializer(request.user).data},
            status_code=status.HTTP_200_OK,
        )


class ProfileUpdateAPIView(APIView):
    """PUT/PATCH /api/accounts/profile/update/ — Update name and phone_number only."""

    permission_classes = [IsAuthenticated]

    def put(self, request):
        return self._update_profile(request, partial=False)

    def patch(self, request):
        return self._update_profile(request, partial=True)

    def _update_profile(self, request, partial: bool):
        serializer = ProfileUpdateSerializer(
            instance=request.user,
            data=request.data,
            partial=partial,
        )
        if not serializer.is_valid():
            return api_error(
                message='Profile update failed.',
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        serializer.save()
        return api_success(
            message='Profile updated successfully.',
            data={'user': UserPublicSerializer(request.user).data},
            status_code=status.HTTP_200_OK,
        )


class ChangePasswordAPIView(APIView):
    """POST /api/accounts/change-password/ — Update password with current-password check."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return api_error(
                message='Password change failed.',
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        update_session_auth_hash(request, request.user)

        return api_success(
            message='Password updated successfully.',
            status_code=status.HTTP_200_OK,
        )


class AdminUserDirectoryAPIView(APIView):
    """GET /api/accounts/admin/users/ — Admin-only user directory endpoint."""

    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        users = User.objects.select_related('operator_profile').all().order_by('-date_joined')[:100]
        return api_success(
            message='User directory retrieved successfully.',
            data={'users': UserPublicSerializer(users, many=True).data},
            status_code=status.HTTP_200_OK,
        )
