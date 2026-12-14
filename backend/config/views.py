"""Project-level API views such as health and connectivity checks."""

from django.db import connections
from django.db.utils import DatabaseError
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckAPIView(APIView):
    """Public backend and database readiness check."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        db_connected = False
        db_error = None
        try:
            conn = connections['default']
            conn.ensure_connection()
            with conn.cursor() as cursor:
                cursor.execute('SELECT 1')
                cursor.fetchone()
            db_connected = True
        except DatabaseError as exc:
            db_error = str(exc)

        payload = {
            'status': 'ok' if db_connected else 'degraded',
            'service': 'BusTripAlert',
            'application_name': 'BusTripAlert',
            'api_version': 'v1',
            'api_status': 'ok' if db_connected else 'unavailable',
            'database_engine': connections['default'].vendor,
            'database': 'connected' if db_connected else 'disconnected',
            'cors_enabled': True,
            'timestamp': timezone.now().isoformat(),
        }
        if db_error:
            payload['database_error'] = db_error

        http_status = status.HTTP_200_OK if db_connected else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(
            {
                'success': db_connected,
                'message': (
                    'BusTripAlert backend is healthy.'
                    if db_connected
                    else 'BusTripAlert backend database check failed.'
                ),
                'data': payload,
            },
            status=http_status,
        )
