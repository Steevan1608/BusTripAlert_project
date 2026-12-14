"""Bus API routes."""

from django.urls import path

from apps.buses.api_views import BusDetailAPIView, BusListCreateAPIView

app_name = 'buses'

urlpatterns = [
    path('', BusListCreateAPIView.as_view(), name='bus_list'),
    path('<int:pk>/', BusDetailAPIView.as_view(), name='bus_detail'),
]
