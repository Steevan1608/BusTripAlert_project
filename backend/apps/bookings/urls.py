"""Journey request API routing."""

from django.urls import path

from apps.bookings.api_views import JourneyRequestListCreateAPIView

app_name = 'bookings'

urlpatterns = [
    path('journey-requests/', JourneyRequestListCreateAPIView.as_view(), name='journey_requests'),
]
