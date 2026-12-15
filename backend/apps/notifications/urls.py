"""Trip alert API routing."""

from django.urls import path

from apps.notifications.views import TripAlertListAPIView

app_name = 'notifications'

urlpatterns = [
    path('alerts/', TripAlertListAPIView.as_view(), name='alert_list'),
]
