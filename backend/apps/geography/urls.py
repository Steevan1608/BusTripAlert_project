from django.urls import path

from apps.geography.api_views import (
    CityListAPIView,
    CountryListAPIView,
    DistrictListAPIView,
    GeographyAdminUpdateAPIView,
    GeographyAdminCreateAPIView,
    GeographyAdminListAPIView,
    GeographyAdminRejectAPIView,
    GeographyAdminVerifyAPIView,
    GeographyDemoAPIView,
    GeographySearchAPIView,
    LocationListAPIView,
    PickupPointListAPIView,
    StateListAPIView,
    StopDetailAPIView,
    StopListAPIView,
    TownListAPIView,
    VillageListAPIView,
)

app_name = 'geography'

urlpatterns = [
    path('demo/', GeographyDemoAPIView.as_view(), name='demo'),
    path('countries/', CountryListAPIView.as_view(), name='countries'),
    path('states/', StateListAPIView.as_view(), name='states'),
    path('districts/', DistrictListAPIView.as_view(), name='districts'),
    path('cities/', CityListAPIView.as_view(), name='cities'),
    path('towns/', TownListAPIView.as_view(), name='towns'),
    path('villages/', VillageListAPIView.as_view(), name='villages'),
    path('locations/', LocationListAPIView.as_view(), name='locations'),
    path('stops/', StopListAPIView.as_view(), name='stops'),
    path('stops/<int:pk>/', StopDetailAPIView.as_view(), name='stop_detail'),
    path('search/', GeographySearchAPIView.as_view(), name='search'),
    path('pickup-points/', PickupPointListAPIView.as_view(), name='pickup_points'),
    path('admin/', GeographyAdminListAPIView.as_view(), name='admin_list'),
    path('admin/<str:model_name>/', GeographyAdminCreateAPIView.as_view(), name='admin_create'),
    path('admin/<str:model_name>/<int:pk>/reject/', GeographyAdminRejectAPIView.as_view(), name='admin_reject'),
    path('admin/<str:model_name>/<int:pk>/verify/', GeographyAdminVerifyAPIView.as_view(), name='admin_verify'),
    path('admin/<str:model_name>/<int:pk>/', GeographyAdminUpdateAPIView.as_view(), name='admin_update'),
    path('<str:model_name>/', GeographyAdminCreateAPIView.as_view(), name='admin_create'),
    path('<str:model_name>/<int:pk>/', GeographyAdminUpdateAPIView.as_view(), name='admin_update'),
]
