"""URL routing for BusTripAlert internal Demo dashboard."""

from django.urls import path

from apps.demo import views

app_name = 'demo'

urlpatterns = [
    path('dashboard/', views.demo_dashboard_view, name='dashboard'),
]
