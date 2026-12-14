"""Application configuration for passengers."""

from django.apps import AppConfig


class PassengersConfig(AppConfig):
    """Passenger profiles, preferences, and boarding pass views (future module)."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.passengers'
    label = 'passengers'
    verbose_name = 'Passengers'
