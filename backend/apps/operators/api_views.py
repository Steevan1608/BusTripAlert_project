"""REST API views for Operator registration, profile ownership, and approval."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.api_views import api_error, api_success
from apps.accounts.permissions import IsAdminRole, IsOperator
from apps.accounts.serializers import UserPublicSerializer
from apps.operators.models import OperatorProfile
from apps.operators.permissions import IsApprovedOperator, IsOperatorProfileOwner
from apps.operators.serializers import (
    OperatorProfileSerializer,
    OperatorRegistrationSerializer,
    OperatorRejectionSerializer,
)


class OperatorRegisterAPIView(APIView):
    """POST /api/operators/register/ — Register an OPERATOR user with PENDING OperatorProfile."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OperatorRegistrationSerializer(data=request.data)
        if not serializer.is_valid():
            return api_error(
                message='Operator registration failed. Please review the highlighted fields.',
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = serializer.save()
        return api_success(
            message='Operator registration submitted. Your account is pending administrator approval.',
            data={
                'user': UserPublicSerializer(user).data,
                'operator_profile': OperatorProfileSerializer(user.operator_profile).data,
            },
            status_code=status.HTTP_201_CREATED,
        )


class MyOperatorProfileAPIView(APIView):
    """GET/POST/PUT/PATCH /api/operators/me/ — Manage the authenticated operator's own profile."""

    permission_classes = [IsAuthenticated, IsOperator]

    def _get_own_profile(self, request):
        return OperatorProfile.objects.select_related('user').filter(user_id=request.user.id).first()

    def get(self, request):
        profile = self._get_own_profile(request)
        if profile is None:
            return api_error(
                message='Operator profile not found for this account.',
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return api_success(
            message='Operator profile retrieved successfully.',
            data={'operator_profile': OperatorProfileSerializer(profile).data},
        )

    def post(self, request):
        if self._get_own_profile(request) is not None:
            return api_error(
                message='Operator profile already exists for this account.',
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        serializer = OperatorProfileSerializer(data=request.data)
        if not serializer.is_valid():
            return api_error(
                message='Could not create operator profile.',
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        profile = serializer.save(
            user=request.user,
            approval_status=OperatorProfile.ApprovalStatus.PENDING,
        )
        return api_success(
            message='Operator profile created and submitted for approval.',
            data={'operator_profile': OperatorProfileSerializer(profile).data},
            status_code=status.HTTP_201_CREATED,
        )

    def put(self, request):
        return self._update(request, partial=False)

    def patch(self, request):
        return self._update(request, partial=True)

    def _update(self, request, partial: bool):
        profile = self._get_own_profile(request)
        if profile is None:
            return api_error(
                message='Operator profile not found for this account.',
                status_code=status.HTTP_404_NOT_FOUND,
            )
        serializer = OperatorProfileSerializer(instance=profile, data=request.data, partial=partial)
        if not serializer.is_valid():
            return api_error(
                message='Operator profile update failed.',
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        serializer.save()
        return api_success(
            message='Operator profile updated successfully.',
            data={'operator_profile': serializer.data},
        )


class OperatorProfileListAPIView(APIView):
    """GET /api/operators/profiles/ — Admin list of all OperatorProfiles."""

    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        qs = OperatorProfile.objects.select_related('user', 'reviewed_by').all()
        status_filter = (request.query_params.get('approval_status') or '').strip().upper()
        if status_filter in OperatorProfile.ApprovalStatus.values:
            qs = qs.filter(approval_status=status_filter)
        return api_success(
            message='Operator profiles retrieved successfully.',
            data={'operators': OperatorProfileSerializer(qs, many=True).data},
        )


class OperatorProfileDetailAPIView(APIView):
    """GET/PUT/PATCH /api/operators/profiles/<pk>/ — Enforces strict owner or admin access."""

    permission_classes = [IsAuthenticated, IsOperatorProfileOwner]

    def _get_authorized_object(self, request, pk: int) -> OperatorProfile:
        profile = get_object_or_404(OperatorProfile.objects.select_related('user'), pk=pk)
        self.check_object_permissions(request, profile)
        return profile

    def get(self, request, pk: int):
        profile = self._get_authorized_object(request, pk)
        return api_success(
            message='Operator profile retrieved successfully.',
            data={'operator_profile': OperatorProfileSerializer(profile).data},
        )

    def put(self, request, pk: int):
        return self._update(request, pk, partial=False)

    def patch(self, request, pk: int):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk: int, partial: bool):
        profile = self._get_authorized_object(request, pk)
        serializer = OperatorProfileSerializer(instance=profile, data=request.data, partial=partial)
        if not serializer.is_valid():
            return api_error(
                message='Operator profile update failed.',
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        serializer.save()
        return api_success(
            message='Operator profile updated successfully.',
            data={'operator_profile': serializer.data},
        )


class OperatorApproveAPIView(APIView):
    """POST /api/operators/profiles/<pk>/approve/ — Admin approves an OperatorProfile."""

    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, pk: int):
        profile = get_object_or_404(OperatorProfile.objects.select_related('user'), pk=pk)
        if profile.user_id == request.user.id:
            return api_error(
                message='Administrators cannot approve their own operator account.',
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        profile.approval_status = OperatorProfile.ApprovalStatus.APPROVED
        profile.rejection_reason = ''
        profile.reviewed_by = request.user
        profile.reviewed_at = timezone.now()
        profile.save(
            update_fields=[
                'approval_status',
                'rejection_reason',
                'reviewed_by',
                'reviewed_at',
                'updated_at',
            ]
        )
        return api_success(
            message=f'Operator "{profile.company_name}" has been approved.',
            data={'operator_profile': OperatorProfileSerializer(profile).data},
        )


class OperatorRejectAPIView(APIView):
    """POST /api/operators/profiles/<pk>/reject/ — Admin rejects an OperatorProfile."""

    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, pk: int):
        profile = get_object_or_404(OperatorProfile.objects.select_related('user'), pk=pk)
        if profile.user_id == request.user.id:
            return api_error(
                message='Administrators cannot reject their own operator account.',
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        serializer = OperatorRejectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        profile.approval_status = OperatorProfile.ApprovalStatus.REJECTED
        profile.rejection_reason = serializer.validated_data['reason']
        profile.reviewed_by = request.user
        profile.reviewed_at = timezone.now()
        profile.save(
            update_fields=[
                'approval_status',
                'rejection_reason',
                'reviewed_by',
                'reviewed_at',
                'updated_at',
            ]
        )
        return api_success(
            message=f'Operator "{profile.company_name}" has been rejected.',
            data={'operator_profile': OperatorProfileSerializer(profile).data},
        )


class ApprovedOperatorWorkspaceAPIView(APIView):
    """GET /api/operators/workspace/ — Operational endpoint gated by IsApprovedOperator."""

    permission_classes = [IsAuthenticated, IsOperator, IsApprovedOperator]

    def get(self, request):
        profile = request.user.operator_profile
        return api_success(
            message='Approved operator operational workspace ready.',
            data={
                'operator_profile': OperatorProfileSerializer(profile).data,
                'capabilities': {
                    'can_manage_fleet': True,
                    'can_manage_routes': True,
                    'can_manage_schedules': True,
                },
            },
        )
