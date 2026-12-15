"""Application configuration for bookings."""

from django.apps import AppConfig


class BookingsConfig(AppConfig):
    """Passenger journey selections; ticket reservations remain future work."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.bookings'
    label = 'bookings'
    verbose_name = 'Bookings'
