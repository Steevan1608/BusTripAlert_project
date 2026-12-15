from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.accounts.api_views import api_success
from apps.notifications.models import TripAlert


class TripAlertListAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        alerts = TripAlert.objects.filter(
            is_active=True,
            end_time__gte=timezone.now(),
        ).select_related('route', 'stop').order_by('start_time', 'alert_id')
        data = [
            {
                'alert_id': alert.alert_id,
                'route_id': alert.route_id,
                'route_name': alert.route.name if alert.route else '',
                'trip_id': alert.trip_id,
                'stop_id': alert.stop_id,
                'stop_name': alert.stop.name if alert.stop else '',
                'alert_type': alert.alert_type,
                'message': alert.message,
                'start_time': alert.start_time,
                'end_time': alert.end_time,
            }
            for alert in alerts
        ]
        return api_success('Active trip alerts retrieved successfully.', {'alerts': data})
