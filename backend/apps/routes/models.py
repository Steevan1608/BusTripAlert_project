"""Operator routes, ordered stops, boarding points, and trip schedules."""

from django.core.validators import MinValueValidator
from django.db import models
from django.conf import settings

from apps.buses.models import Bus
from apps.geography.models import BusStop
from apps.operators.models import OperatorProfile


class Route(models.Model):
    class ApprovalStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING = 'PENDING', 'Pending Verification'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    operator = models.ForeignKey(
        OperatorProfile,
        on_delete=models.CASCADE,
        related_name='routes',
        null=True,
        blank=True,
    )
    unique_identifier = models.CharField(max_length=80, unique=True, blank=True)
    name = models.CharField(max_length=150)
    origin = models.CharField(max_length=120)
    destination = models.CharField(max_length=120)
    distance_km = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        null=True,
        blank=True,
    )
    estimated_duration_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        null=True,
        blank=True,
    )
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.DRAFT,
    )
    verification_status = models.CharField(max_length=20, default='UNVERIFIED')
    provenance = models.CharField(max_length=300, blank=True, default='')
    provenance_name = models.CharField(max_length=150, blank=True, default='')
    verification_notes = models.TextField(blank=True, default='')
    rejection_reason = models.TextField(blank=True, default='')
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='rejected_routes',
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    geometry = models.JSONField(default=dict, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='verified_routes',
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    geometry_provenance = models.CharField(max_length=300, blank=True, default='')
    geometry_source_name = models.CharField(max_length=150, blank=True, default='')
    geometry_verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='verified_route_geometries',
    )
    geometry_verified_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'routes_route'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['operator', 'is_active'], name='idx_route_operator_active')]

    def __str__(self):
        return f'{self.origin} -> {self.destination}'

    def save(self, *args, **kwargs):
        if not self.unique_identifier:
            base = f'{self.origin}-{self.destination}'.upper()
            import re
            slug = re.sub(r'[^A-Z0-9]+', '-', base).strip('-')
            candidate = slug
            suffix = 2
            while Route.objects.filter(unique_identifier=candidate).exclude(pk=self.pk).exists():
                candidate = f'{slug}-{suffix}'
                suffix += 1
            self.unique_identifier = candidate
        super().save(*args, **kwargs)

    @property
    def ordered_stops(self):
        return self.stops.filter(is_active=True).select_related(
            'geography_stop',
            'geography_stop__city__district__state',
            'geography_stop__locality',
        ).order_by('sequence', 'id')

    def eligibility(self):
        stops = list(self.ordered_stops)
        unique_places = {
            stop.geography_stop_id for stop in stops if stop.geography_stop_id is not None
        }
        verified_stops = [
            stop for stop in stops
            if (
                stop.is_verified
                and stop.verified_by_id
                and stop.provenance.strip()
                and stop.provenance_name.strip()
                and stop.verification_notes.strip()
                and stop.geography_stop_id
                and stop.geography_stop.has_verified_geography
            )
        ]
        intermediate = stops[1:-1]
        gps_verified = [
            stop for stop in stops
            if stop.latitude is not None and stop.longitude is not None
            and stop.gps_status == 'VERIFIED'
            and stop.gps_provenance.strip()
            and stop.gps_source_name.strip()
        ]
        incomplete = []
        if len(stops) < 15:
            incomplete.append('At least 15 ordered stops are required.')
        if len(intermediate) < 13:
            incomplete.append('At least 13 intermediate stops are required.')
        if len(verified_stops) < 15:
            incomplete.append(
                'All 15+ route stops and their geography records require admin verification and provenance.'
            )
        if len(unique_places) < len(stops) or len(unique_places) != len(stops):
            incomplete.append('Route stops must reference distinct geography records.')
        if (
            self.verified_by_id is None
            or not self.provenance.strip()
            or not self.provenance_name.strip()
            or not self.verification_notes.strip()
        ):
            incomplete.append(
                'Route requires an administrator verification record, named source, URL, and evidence notes.'
            )
        if stops and [stop.sequence for stop in stops] != list(range(1, len(stops) + 1)):
            incomplete.append('Route stop sequence must be contiguous and ordered from 1.')
        first_location = (
            stops[0].geography_stop.city.name
            if stops and stops[0].geography_stop_id
            else stops[0].name if stops else ''
        )
        last_location = (
            stops[-1].geography_stop.city.name
            if stops and stops[-1].geography_stop_id
            else stops[-1].name if stops else ''
        )
        if stops and first_location.casefold() != self.origin.casefold():
            incomplete.append('The first stop must match the route origin.')
        if stops and last_location.casefold() != self.destination.casefold():
            incomplete.append('The last stop must match the route destination.')
        if any(stop.geography_stop_id is None for stop in stops):
            incomplete.append('Every route stop must reference a geography master stop.')
        coordinate_stops = [
            stop for stop in stops
            if stop.latitude is not None or stop.longitude is not None
        ]
        if len(gps_verified) < len(coordinate_stops):
            incomplete.append('Every supplied stop coordinate requires GPS verification and provenance.')
        if self.geometry and (
            not self.geometry_provenance.strip()
            or not self.geometry_source_name.strip()
            or self.geometry_verified_by_id is None
        ):
            incomplete.append('Supplied route geometry requires independent verification and provenance.')
        return {
            'eligible': not incomplete,
            'stop_count': len(stops),
            'verified_stop_count': len(verified_stops),
            'intermediate_stop_count': len(intermediate),
            'gps_verified_stop_count': len(gps_verified),
            'geometry_verified': bool(
                self.geometry
                and self.geometry_provenance.strip()
                and self.geometry_source_name.strip()
                and self.geometry_verified_by_id
            ),
            'reasons': incomplete,
        }


class RouteStop(models.Model):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name='stops')
    geography_stop = models.ForeignKey(
        BusStop,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='route_stops',
    )
    name = models.CharField(max_length=150)
    sequence = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    gps_status = models.CharField(max_length=20, default='UNKNOWN')
    gps_provenance = models.CharField(max_length=300, blank=True, default='')
    gps_source_name = models.CharField(max_length=150, blank=True, default='')
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='verified_route_stops',
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_status = models.CharField(max_length=20, default='UNVERIFIED')
    provenance = models.CharField(max_length=300, blank=True, default='')
    provenance_name = models.CharField(max_length=150, blank=True, default='')
    verification_notes = models.TextField(blank=True, default='')
    is_boarding_point = models.BooleanField(default=True)
    estimated_arrival_offset_minutes = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'routes_route_stop'
        ordering = ['sequence', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['route', 'sequence'],
                condition=models.Q(is_active=True),
                name='uniq_route_stop_sequence',
            ),
            models.UniqueConstraint(
                fields=['route', 'geography_stop'],
                condition=models.Q(is_active=True, geography_stop__isnull=False),
                name='uniq_route_geography_stop',
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError('Latitude and longitude must be supplied together.')
        if self.geography_stop_id:
            stop = self.geography_stop
            if self.route.operator_id and not stop.is_active:
                raise ValidationError('Inactive geography stops cannot be added to operator routes.')
            if stop.latitude is not None and stop.longitude is not None:
                if self.latitude is not None and (
                    str(self.latitude) != str(stop.latitude)
                    or str(self.longitude) != str(stop.longitude)
                ):
                    raise ValidationError('Route stop coordinates must match its geography stop.')

    def __str__(self):
        return f'{self.sequence}. {self.name}'


class TripSchedule(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = 'SCHEDULED', 'Scheduled'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    operator = models.ForeignKey(OperatorProfile, on_delete=models.CASCADE, related_name='schedules')
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name='schedules')
    bus = models.ForeignKey(Bus, on_delete=models.PROTECT, related_name='schedules')
    departure_at = models.DateTimeField()
    arrival_at = models.DateTimeField()
    fare = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0)])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'routes_trip_schedule'
        ordering = ['departure_at']
        constraints = [
            models.CheckConstraint(condition=models.Q(arrival_at__gt=models.F('departure_at')), name='chk_trip_arrival_after_departure'),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.route_id and self.bus_id:
            if self.route.operator_id != self.bus.operator_id:
                raise ValidationError('Route and bus must belong to the same operator.')
            if self.route.operator_id != self.operator_id:
                raise ValidationError('Schedule must belong to the route and bus operator.')
        if self.arrival_at and self.departure_at and self.arrival_at <= self.departure_at:
            raise ValidationError('Arrival time must be later than departure time.')
