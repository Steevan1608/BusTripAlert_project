"""Application configuration for tracking."""

from django.apps import AppConfig


class TrackingConfig(AppConfig):
    """Real-time GPS telemetry, map tracking, and ETA engine (future module)."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.tracking'
    label = 'tracking'
    verbose_name = 'Tracking'
