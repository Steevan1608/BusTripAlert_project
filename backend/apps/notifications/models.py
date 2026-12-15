"""Passenger trip alerts imported from GTFS-style alert datasets."""

from django.db import models

from apps.geography.models import BusStop
from apps.routes.models import Route, TripSchedule


class TripAlert(models.Model):
    alert_id = models.CharField(max_length=80, unique=True)
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name='alerts', null=True, blank=True)
    trip_schedule = models.ForeignKey(
        TripSchedule,
        on_delete=models.CASCADE,
        related_name='alerts',
        null=True,
        blank=True,
    )
    trip_id = models.CharField(max_length=80, blank=True, default='')
    stop = models.ForeignKey(BusStop, on_delete=models.CASCADE, related_name='alerts', null=True, blank=True)
    alert_type = models.CharField(max_length=30)
    message = models.CharField(max_length=500)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_time', 'alert_id']
        indexes = [
            models.Index(fields=['is_active', 'start_time'], name='idx_trip_alert_active_start'),
        ]

    def __str__(self):
        return f'{self.alert_id}: {self.alert_type}'
