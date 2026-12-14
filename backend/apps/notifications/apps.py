"""Application configuration for notifications."""

from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    """Boarding alerts, destination alerts, SMS, and AI voice calls (future module)."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.notifications'
    label = 'notifications'
    verbose_name = 'Notifications'
