from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower


class GeoValidatedModel(models.Model):
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    source_type = models.CharField(max_length=50, blank=True, default='')
    rejection_reason = models.TextField(blank=True, default='')
    provenance = models.CharField(
        max_length=300,
        blank=True,
        default='',
        help_text='Source or dataset reference for this geography record.',
    )
    provenance_name = models.CharField(max_length=150, blank=True, default='')
    verification_notes = models.TextField(blank=True, default='')
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='%(app_label)s_%(class)s_verified_records',
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

    @property
    def verification_status(self):
        if self.rejection_reason:
            return 'REJECTED'
        return 'VERIFIED' if self.is_verified else 'UNVERIFIED'


class Country(GeoValidatedModel):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=10, unique=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), name='uniq_geography_country_name_ci'),
            models.UniqueConstraint(Lower('code'), name='uniq_geography_country_code_ci'),
        ]

    def __str__(self):
        return self.name


class State(GeoValidatedModel):
    country = models.ForeignKey(
        Country,
        on_delete=models.PROTECT,
        related_name='states',
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=10, unique=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), name='uniq_geography_state_name_ci'),
            models.UniqueConstraint(Lower('code'), name='uniq_geography_state_code_ci'),
        ]

    def __str__(self):
        return self.name


class District(GeoValidatedModel):
    state = models.ForeignKey(State, on_delete=models.CASCADE, related_name='districts')
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ['state__name', 'name']
        constraints = [
            models.UniqueConstraint(
                F('state'),
                Lower('name'),
                name='uniq_geography_district_ci',
            ),
        ]

    def __str__(self):
        return f'{self.name}, {self.state.name}'


class City(GeoValidatedModel):
    class LocationKind(models.TextChoices):
        CITY = 'CITY', 'City'
        TOWN = 'TOWN', 'Town'
        VILLAGE = 'VILLAGE', 'Village'

    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name='cities')
    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=20, choices=LocationKind.choices, default=LocationKind.CITY)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    gps_provenance = models.CharField(max_length=300, blank=True, default='')
    gps_source_name = models.CharField(max_length=150, blank=True, default='')

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                F('district'),
                Lower('name'),
                F('kind'),
                name='uniq_geography_city_ci',
            ),
        ]

    def clean(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError('Latitude and longitude must be supplied together.')

    def __str__(self):
        return self.name


class Locality(GeoValidatedModel):
    class LocalityKind(models.TextChoices):
        LOCALITY = 'LOCALITY', 'Locality'
        AREA = 'AREA', 'Area'
        COLONY = 'COLONY', 'Colony'
        NEIGHBORHOOD = 'NEIGHBORHOOD', 'Neighborhood'

    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='localities')
    name = models.CharField(max_length=180)
    kind = models.CharField(max_length=20, choices=LocalityKind.choices, default=LocalityKind.LOCALITY)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    gps_provenance = models.CharField(max_length=300, blank=True, default='')
    gps_source_name = models.CharField(max_length=150, blank=True, default='')

    class Meta:
        ordering = ['city__name', 'name']
        constraints = [
            models.UniqueConstraint(
                F('city'),
                Lower('name'),
                F('kind'),
                name='uniq_geography_locality_ci',
            ),
        ]

    def clean(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError('Latitude and longitude must be supplied together.')

    def __str__(self):
        return f'{self.name}, {self.city.name}'


class BusStop(GeoValidatedModel):
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name='bus_stops')
    locality = models.ForeignKey(
        Locality,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bus_stops',
    )
    name = models.CharField(max_length=180)
    code = models.CharField(max_length=40, blank=True, default='')
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    gps_provenance = models.CharField(max_length=300, blank=True, default='')
    gps_source_name = models.CharField(max_length=150, blank=True, default='')
    is_pickup = models.BooleanField(default=False)
    is_approved_pickup = models.BooleanField(default=False)

    class Meta:
        ordering = ['city__name', 'name']
        constraints = [
            models.UniqueConstraint(
                F('city'),
                Lower('name'),
                name='uniq_geography_stop_ci',
            ),
            models.UniqueConstraint(
                F('city'),
                Lower('code'),
                condition=~Q(code=''),
                name='uniq_geography_stop_code_ci',
            ),
        ]

    def clean(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError('Latitude and longitude must be supplied together.')
        if self.is_approved_pickup and not self.is_pickup:
            raise ValidationError('An approved pickup must also be a pickup stop.')
        if self.locality_id and self.locality.city_id != self.city_id:
            raise ValidationError('Bus stop locality must belong to the same city.')

    @property
    def has_verified_geography(self):
        records = [self, self.city, self.city.district, self.city.district.state]
        if self.locality_id:
            records.append(self.locality)
        verified_records = all(
            record.is_active
            and record.is_verified
            and record.verified_by_id is not None
            and bool(record.provenance.strip())
            and bool(record.provenance_name.strip())
            and bool(record.verification_notes.strip())
            for record in records
        )
        coordinates_are_sourced = all(
            (record.latitude is None and record.longitude is None)
            or (
                record.latitude is not None
                and record.longitude is not None
                and bool(record.gps_provenance.strip())
                and bool(record.gps_source_name.strip())
            )
            for record in records
            if hasattr(record, 'latitude')
        )
        return (
            verified_records
            and coordinates_are_sourced
            and (self.locality_id is None or self.locality.city_id == self.city_id)
        )

    def __str__(self):
        return f'{self.name}, {self.city.name}'
