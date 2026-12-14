"""Application configuration for demo."""

from django.apps import AppConfig


class DemoConfig(AppConfig):
    """Demonstration and simulation utilities for testing future features (future module)."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.demo'
    label = 'demo'
    verbose_name = 'Demo'
