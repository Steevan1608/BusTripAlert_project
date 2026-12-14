"""Application configuration for bookings."""

from django.apps import AppConfig


class BookingsConfig(AppConfig):
    """Ticket reservations, seat selection, and QR tickets (future module)."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.bookings'
    label = 'bookings'
    verbose_name = 'Bookings'
