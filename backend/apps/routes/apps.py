"""Application configuration for routes."""

from django.apps import AppConfig


class RoutesConfig(AppConfig):
    """Routes, stops, boarding points, and trip schedules."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.routes'
    label = 'routes'
    verbose_name = 'Routes'
