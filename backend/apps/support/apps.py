"""Application configuration for support."""

from django.apps import AppConfig


class SupportConfig(AppConfig):
    """Customer support tickets, FAQs, and SOS assistance (future module)."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.support'
    label = 'support'
    verbose_name = 'Support'
