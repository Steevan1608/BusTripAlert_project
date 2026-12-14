"""Protected internal demo API views for BusTripAlert."""

from django.conf import settings
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.api_views import ProtectedDemoLoginAPIView, api_success
from apps.accounts.permissions import IsDemoOrAdmin
from apps.accounts.serializers import UserPublicSerializer


class DemoLoginAliasAPIView(ProtectedDemoLoginAPIView):
    """POST /api/demo/login/ — Protected internal demo login alias."""


class DemoStatusAPIView(APIView):
    """GET /api/demo/status/ — Verify internal demo workspace authorization."""

    permission_classes = [IsAuthenticated, IsDemoOrAdmin]

    def get(self, request):
        return api_success(
            message='Internal demo workspace verified.',
            data={
                'demo_login_enabled': getattr(settings, 'DEMO_LOGIN_ENABLED', False),
                'user': UserPublicSerializer(request.user).data,
                'capabilities': {
                    'can_simulate_gps': True,
                    'can_trigger_mock_alerts': True,
                    'isolated_demo_mode': True,
                },
            },
        )
