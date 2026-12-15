"""Route, stop, and trip schedule API routes."""

from django.urls import path

from apps.routes.api_views import (
    RouteDetailAPIView,
    RouteListCreateAPIView,
    RouteStopDetailAPIView,
    RouteStopListCreateAPIView,
    ScheduleDetailAPIView,
    RouteSearchAPIView,
    RouteMapAPIView,
    RouteEligibilityAPIView,
    RouteAdminApproveAPIView,
    RouteAdminRejectAPIView,
    RouteAdminVerifyAPIView,
    RouteSubmitAPIView,
    RouteStopAdminVerifyAPIView,
    RouteStopReorderAPIView,
    ScheduleListCreateAPIView,
)

app_name = 'routes'

urlpatterns = [
    path('', RouteListCreateAPIView.as_view(), name='route_list'),
    path('search/', RouteSearchAPIView.as_view(), name='route_search'),
    path('<int:pk>/', RouteDetailAPIView.as_view(), name='route_detail'),
    path('<int:pk>/map/', RouteMapAPIView.as_view(), name='route_map'),
    path('<int:pk>/eligibility/', RouteEligibilityAPIView.as_view(), name='route_eligibility'),
    path('<int:pk>/approve/', RouteAdminApproveAPIView.as_view(), name='route_approve'),
    path('<int:pk>/reject/', RouteAdminRejectAPIView.as_view(), name='route_reject'),
    path('<int:pk>/submit/', RouteSubmitAPIView.as_view(), name='route_submit'),
    path('<int:pk>/verify/', RouteAdminVerifyAPIView.as_view(), name='route_verify'),
    path('<int:route_pk>/stops/', RouteStopListCreateAPIView.as_view(), name='stop_list'),
    path('<int:route_pk>/stops/reorder/', RouteStopReorderAPIView.as_view(), name='stop_reorder'),
    path('<int:route_pk>/stops/<int:pk>/verify/', RouteStopAdminVerifyAPIView.as_view(), name='stop_verify'),
    path('<int:route_pk>/stops/<int:pk>/', RouteStopDetailAPIView.as_view(), name='stop_detail'),
    path('schedules/', ScheduleListCreateAPIView.as_view(), name='schedule_list'),
    path('schedules/<int:pk>/', ScheduleDetailAPIView.as_view(), name='schedule_detail'),
]
