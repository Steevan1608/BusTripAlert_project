"""Application configuration for buses."""

from django.apps import AppConfig


class BusesConfig(AppConfig):
    """Bus inventory, vehicle specifications, and seat layouts."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.buses'
    label = 'buses'
    verbose_name = 'Buses'
