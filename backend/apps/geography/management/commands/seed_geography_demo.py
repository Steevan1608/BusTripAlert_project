from django.core.management.base import BaseCommand
from django.db import transaction

from apps.geography.models import BusStop, City, Country, District, Locality, State


DEMO_MARKER = 'GEOGRAPHY_DEMO_DATA'
DEMO_SOURCE_NAME = 'Local development demo'
DEMO_NOTES = 'Synthetic development record. UNVERIFIED and NOT APPROVED.'


class Command(BaseCommand):
    help = 'Seed repeat-safe, explicitly synthetic geography records for UI demonstration.'

    @transaction.atomic
    def handle(self, *args, **options):
        country, _ = Country.objects.get_or_create(
            code='IN',
            defaults={
                'name': 'India',
                'is_active': True,
                'is_verified': False,
                'provenance': DEMO_MARKER,
                'provenance_name': DEMO_SOURCE_NAME,
                'verification_notes': DEMO_NOTES,
            },
        )
        state, _ = State.objects.get_or_create(
            code='AP',
            defaults={
                'country': country,
                'name': 'Andhra Pradesh',
                'is_active': True,
                'is_verified': False,
                'provenance': DEMO_MARKER,
                'provenance_name': DEMO_SOURCE_NAME,
                'verification_notes': DEMO_NOTES,
            },
        )
        if state.country_id is None:
            state.country = country
            state.save(update_fields=['country', 'updated_at'])
        district, _ = District.objects.get_or_create(
            state=state,
            name='Krishna',
            defaults={
                'is_active': True,
                'is_verified': False,
                'provenance': DEMO_MARKER,
                'provenance_name': DEMO_SOURCE_NAME,
                'verification_notes': DEMO_NOTES,
            },
        )
        city, _ = City.objects.get_or_create(
            district=district,
            name='Vijayawada',
            kind=City.LocationKind.CITY,
            defaults={
                'is_active': True,
                'is_verified': False,
                'latitude': None,
                'longitude': None,
                'gps_provenance': '',
                'gps_source_name': '',
                'provenance': DEMO_MARKER,
                'provenance_name': DEMO_SOURCE_NAME,
                'verification_notes': DEMO_NOTES,
            },
        )
        locality, _ = Locality.objects.get_or_create(
            city=city,
            name='Central Area',
            kind=Locality.LocalityKind.AREA,
            defaults={
                'is_active': True,
                'is_verified': False,
                'latitude': None,
                'longitude': None,
                'gps_provenance': '',
                'gps_source_name': '',
                'provenance': DEMO_MARKER,
                'provenance_name': DEMO_SOURCE_NAME,
                'verification_notes': DEMO_NOTES,
            },
        )
        BusStop.objects.get_or_create(
            city=city,
            name='Vijayawada Bus Stand',
            defaults={
                'locality': locality,
                'code': 'DEMO-VJA-01',
                'latitude': None,
                'longitude': None,
                'gps_provenance': '',
                'gps_source_name': '',
                'is_pickup': True,
                'is_approved_pickup': False,
                'is_active': True,
                'is_verified': False,
                'provenance': DEMO_MARKER,
                'provenance_name': DEMO_SOURCE_NAME,
                'verification_notes': DEMO_NOTES,
            },
        )

        for index in range(1, 16):
            number = f'{index:02d}'
            demo_state, _ = State.objects.get_or_create(
                code=f'D{index:03d}',
                defaults={
                    'country': country,
                    'name': f'Demo State {number}',
                    'is_active': True,
                    'is_verified': False,
                    'provenance': DEMO_MARKER,
                    'provenance_name': DEMO_SOURCE_NAME,
                    'verification_notes': DEMO_NOTES,
                },
            )
            demo_district, _ = District.objects.get_or_create(
                state=demo_state,
                name=f'Demo District {number}',
                defaults={
                    'is_active': True,
                    'is_verified': False,
                    'provenance': DEMO_MARKER,
                    'provenance_name': DEMO_SOURCE_NAME,
                    'verification_notes': DEMO_NOTES,
                },
            )
            demo_city, _ = City.objects.get_or_create(
                district=demo_district,
                name=f'Demo City {number}',
                kind=City.LocationKind.CITY,
                defaults={
                    'is_active': True,
                    'latitude': None,
                    'longitude': None,
                    'gps_provenance': '',
                    'gps_source_name': '',
                    'provenance': DEMO_MARKER,
                    'provenance_name': DEMO_SOURCE_NAME,
                    'verification_notes': DEMO_NOTES,
                },
            )
            demo_locality, _ = Locality.objects.get_or_create(
                city=demo_city,
                name=f'Demo Locality {number}',
                kind=Locality.LocalityKind.LOCALITY,
                defaults={
                    'is_active': True,
                    'latitude': None,
                    'longitude': None,
                    'gps_provenance': '',
                    'gps_source_name': '',
                    'provenance': DEMO_MARKER,
                    'provenance_name': DEMO_SOURCE_NAME,
                    'verification_notes': DEMO_NOTES,
                },
            )
            BusStop.objects.get_or_create(
                city=demo_city,
                code=f'DEMO-STOP-{index:03d}',
                defaults={
                    'locality': demo_locality,
                    'name': f'Demo Bus Stop {number}',
                    'latitude': None,
                    'longitude': None,
                    'gps_provenance': '',
                    'gps_source_name': '',
                    'is_pickup': True,
                    'is_approved_pickup': False,
                    'is_active': True,
                    'is_verified': False,
                    'provenance': DEMO_MARKER,
                    'provenance_name': DEMO_SOURCE_NAME,
                    'verification_notes': DEMO_NOTES,
                },
            )

        self.stdout.write(self.style.SUCCESS(
            'Seeded demo geography including 15 synthetic states, districts, cities, '
            'localities, and bus stops, plus the Vijayawada example.'
        ))
        self.stdout.write(
            'All records are GEOGRAPHY_DEMO_DATA, UNVERIFIED, and NOT APPROVED.'
        )
