"""API URL routing for protected internal Demo module."""

from django.urls import path

from apps.demo import api_views

app_name = 'demo_api'

urlpatterns = [
    path('login/', api_views.DemoLoginAliasAPIView.as_view(), name='login'),
    path('status/', api_views.DemoStatusAPIView.as_view(), name='status'),
]
