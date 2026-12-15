"""Passenger journey selections. Booking and ticketing remain separate future work."""

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.geography.models import BusStop


class JourneyRequest(models.Model):
    class Status(models.TextChoices):
        SAVED = 'SAVED', 'Saved'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='journey_requests',
    )
    pickup_stop = models.ForeignKey(
        BusStop,
        on_delete=models.PROTECT,
        related_name='pickup_journey_requests',
    )
    destination_stop = models.ForeignKey(
        BusStop,
        on_delete=models.PROTECT,
        related_name='destination_journey_requests',
    )
    is_demo = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SAVED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=~Q(pickup_stop=F('destination_stop')),
                name='chk_journey_distinct_stops',
            ),
        ]

    def __str__(self):
        return f'{self.pickup_stop} to {self.destination_stop}'
