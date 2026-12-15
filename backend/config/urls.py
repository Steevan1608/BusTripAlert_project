"""Root URL configuration for BusTripAlert.

Includes core authentication/dashboard routes and clean integration mount points
for future feature modules.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from config.views import HealthCheckAPIView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('apps.accounts.urls')),

    # API version 1
    path('api/v1/health/', HealthCheckAPIView.as_view(), name='api_v1_health'),
    path('api/v1/accounts/', include('apps.accounts.api_urls')),
    path('api/v1/operators/', include('apps.operators.api_urls')),
    path('api/v1/buses/', include('apps.buses.urls', namespace='buses_api_v1')),
    path('api/v1/routes/', include('apps.routes.urls', namespace='routes_api_v1')),
    path('api/v1/geography/', include('apps.geography.urls', namespace='geography_api_v1')),
    path('api/v1/bookings/', include('apps.bookings.urls', namespace='bookings_api_v1')),
    path('api/v1/demo/', include('apps.demo.api_urls')),
    path(
        'api/v1/notifications/',
        include('apps.notifications.urls', namespace='notifications_api_v1'),
    ),

    # Backward-compatible health alias
    path('api/health/', HealthCheckAPIView.as_view(), name='api_health'),

    # Modular app routes
    path('passengers/', include('apps.passengers.urls')),
    path('operators/', include('apps.operators.urls')),
    path('buses/', include('apps.buses.urls', namespace='buses_web')),
    path('routes/', include('apps.routes.urls', namespace='routes_web')),
    path('bookings/', include('apps.bookings.urls')),
    path('tracking/', include('apps.tracking.urls')),
    path('notifications/', include('apps.notifications.urls')),
    path('payments/', include('apps.payments.urls')),
    path('support/', include('apps.support.urls')),
    path('admin-panel/', include('apps.admin_panel.urls')),
    path('demo/', include('apps.demo.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
