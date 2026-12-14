"""Centralized version 1 API routing for BusTripAlert."""

from django.urls import include, path

urlpatterns = [
    path('accounts/', include('apps.accounts.api_urls', namespace='accounts_api_v1')),
    path('operators/', include('apps.operators.api_urls', namespace='operators_api_v1')),
    path('demo/', include('apps.demo.api_urls', namespace='demo_api_v1')),
]
