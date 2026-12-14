"""Application configuration for admin_panel."""

from django.apps import AppConfig


class AdminPanelConfig(AppConfig):
    """Platform-wide administrative monitoring and reporting (future module)."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.admin_panel'
    label = 'admin_panel'
    verbose_name = 'Admin Panel'
