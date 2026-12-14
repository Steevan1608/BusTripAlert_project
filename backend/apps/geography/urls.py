from django.urls import path

from apps.geography.api_views import (
    CityListAPIView,
    DistrictListAPIView,
    GeographyAdminUpdateAPIView,
    GeographyAdminCreateAPIView,
    GeographyAdminListAPIView,
    GeographyAdminVerifyAPIView,
    GeographySearchAPIView,
    LocationListAPIView,
    PickupPointListAPIView,
    StateListAPIView,
    StopDetailAPIView,
    StopListAPIView,
)

app_name = 'geography'

urlpatterns = [
    path('states/', StateListAPIView.as_view(), name='states'),
    path('districts/', DistrictListAPIView.as_view(), name='districts'),
    path('cities/', CityListAPIView.as_view(), name='cities'),
    path('locations/', LocationListAPIView.as_view(), name='locations'),
    path('stops/', StopListAPIView.as_view(), name='stops'),
    path('stops/<int:pk>/', StopDetailAPIView.as_view(), name='stop_detail'),
    path('search/', GeographySearchAPIView.as_view(), name='search'),
    path('pickup-points/', PickupPointListAPIView.as_view(), name='pickup_points'),
    path('admin/', GeographyAdminListAPIView.as_view(), name='admin_list'),
    path('admin/<str:model_name>/', GeographyAdminCreateAPIView.as_view(), name='admin_create'),
    path('admin/<str:model_name>/<int:pk>/verify/', GeographyAdminVerifyAPIView.as_view(), name='admin_verify'),
    path('admin/<str:model_name>/<int:pk>/', GeographyAdminUpdateAPIView.as_view(), name='admin_update'),
    path('<str:model_name>/', GeographyAdminCreateAPIView.as_view(), name='admin_create'),
    path('<str:model_name>/<int:pk>/', GeographyAdminUpdateAPIView.as_view(), name='admin_update'),
]
