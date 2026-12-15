import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geography.models import BusStop, City, Country, District, Locality, State


DEFAULT_CSV = (
    Path(__file__).resolve().parents[4]
    / 'data'
    / 'geography'
    / 'geography_telangan_andhra_pradesh.csv'
)
DEMO_MARKER = 'DEMO_DATA'
DEMO_SOURCE_NAME = 'Bundled local geography CSV'
DEMO_NOTES = 'Synthetic local development record. UNVERIFIED and NOT APPROVED.'
EXPECTED_COLUMNS = (
    'name',
    'code',
    'country',
    'state',
    'district',
    'city',
    'locality',
    'latitude',
    'longitude',
    'source_type',
    'verification_status',
)


class Command(BaseCommand):
    help = 'Repeatably import the bundled Telangana/Andhra Pradesh geography CSV as demo candidates.'

    def add_arguments(self, parser):
        parser.add_argument('csv_file', nargs='?', default=str(DEFAULT_CSV))

    @transaction.atomic
    def handle(self, *args, **options):
        csv_file = Path(options['csv_file']).resolve()
        if not csv_file.is_file():
            raise CommandError(f'Could not read geography CSV: {csv_file}')

        counts = {
            'countries': 0,
            'states': 0,
            'districts': 0,
            'cities': 0,
            'localities': 0,
            'stops': 0,
        }

        try:
            with csv_file.open('r', encoding='utf-8-sig', newline='') as handle:
                reader = csv.DictReader(handle)
                if tuple(reader.fieldnames or ()) != EXPECTED_COLUMNS:
                    raise CommandError(
                        'CSV columns must be exactly: '
                        + ','.join(EXPECTED_COLUMNS)
                    )
                rows = list(reader)
        except OSError as exc:
            raise CommandError(f'Could not read geography CSV: {exc}') from exc

        country_map = {}
        state_map = {}
        district_map = {}
        city_map = {}
        locality_map = {}

        for line_number, row in enumerate(rows, start=2):
            for field in (
                'name', 'code', 'country', 'state', 'district',
                'city', 'locality', 'source_type', 'verification_status',
            ):
                if not str(row.get(field) or '').strip():
                    raise CommandError(f'CSV row {line_number}: {field} is required.')
            if row['verification_status'].strip().upper() != 'UNVERIFIED':
                raise CommandError(
                    f'CSV row {line_number}: demo imports must use UNVERIFIED status.'
                )
            latitude_text = (row.get('latitude') or '').strip()
            longitude_text = (row.get('longitude') or '').strip()
            if bool(latitude_text) != bool(longitude_text):
                raise CommandError(
                    f'CSV row {line_number}: latitude and longitude must be supplied together.'
                )
            latitude = longitude = None
            if latitude_text:
                try:
                    latitude = Decimal(latitude_text)
                    longitude = Decimal(longitude_text)
                except InvalidOperation as exc:
                    raise CommandError(
                        f'CSV row {line_number}: coordinates must be decimal numbers.'
                    ) from exc
                if (
                    not latitude.is_finite()
                    or not longitude.is_finite()
                    or not -90 <= latitude <= 90
                    or not -180 <= longitude <= 180
                ):
                    raise CommandError(
                        f'CSV row {line_number}: coordinates are outside valid GPS ranges.'
                    )

            country_name = row['country'].strip()
            country_code = 'IN' if country_name.casefold() == 'india' else country_name[:10].upper()
            country = country_map.get(country_name)
            if country is None:
                country, created = self._get_unverified(
                    Country,
                    {'code': country_code},
                    {
                        'name': country_name,
                        'code': country_code,
                        'source_type': row['source_type'].strip(),
                    },
                )
                country_map[country_name] = country
                counts['countries'] += int(created)

            state_name = row['state'].strip()
            state_code = (
                'TG' if state_name.casefold() == 'telangana'
                else 'AP' if state_name.casefold() == 'andhra pradesh'
                else ''.join(part[0] for part in state_name.split() if part).upper()[:10]
            )
            state = state_map.get(state_name)
            if state is None:
                state, created = self._get_unverified(
                    State,
                    {'code': state_code},
                    {
                        'country': country,
                        'name': state_name,
                        'code': state_code,
                        'source_type': row['source_type'].strip(),
                    },
                )
                if state.country_id is None and not state.is_verified:
                    state.country = country
                    state.save(update_fields=['country', 'updated_at'])
                state_map[state_name] = state
                counts['states'] += int(created)

            district_name = row['district'].strip()
            district_key = (state_name, district_name)
            district = district_map.get(district_key)
            if district is None:
                district, created = self._get_unverified(
                    District,
                    {'state': state, 'name__iexact': district_name},
                    {
                        'state': state,
                        'name': district_name,
                        'source_type': row['source_type'].strip(),
                    },
                )
                district_map[district_key] = district
                counts['districts'] += int(created)

            city_name = row['city'].strip()
            city_key = (state_name, district_name, city_name)
            city = city_map.get(city_key)
            if city is None:
                city, created = self._get_unverified(
                    City,
                    {
                        'district': district,
                        'name__iexact': city_name,
                        'kind': City.LocationKind.CITY,
                    },
                    {
                        'district': district,
                        'name': city_name,
                        'kind': City.LocationKind.CITY,
                        'source_type': row['source_type'].strip(),
                    },
                )
                city_map[city_key] = city
                counts['cities'] += int(created)

            locality_name = row['locality'].strip()
            locality_key = (state_name, district_name, city_name, locality_name)
            locality = locality_map.get(locality_key)
            if locality is None:
                locality, created = self._get_unverified(
                    Locality,
                    {
                        'city': city,
                        'name__iexact': locality_name,
                        'kind': Locality.LocalityKind.LOCALITY,
                    },
                    {
                        'city': city,
                        'name': locality_name,
                        'kind': Locality.LocalityKind.LOCALITY,
                        'source_type': row['source_type'].strip(),
                    },
                )
                locality_map[locality_key] = locality
                counts['localities'] += int(created)

            stop_name = row['name'].strip()
            stop_code = row['code'].strip()
            stop, created = self._get_unverified(
                BusStop,
                {'city': city, 'code': stop_code},
                {
                    'city': city,
                    'locality': locality,
                    'name': stop_name,
                    'code': stop_code,
                    'is_pickup': True,
                    'is_approved_pickup': False,
                    'latitude': latitude,
                    'longitude': longitude,
                    'gps_provenance': '',
                    'gps_source_name': '',
                    'source_type': row['source_type'].strip(),
                },
            )
            counts['stops'] += int(created)

        self.stdout.write(self.style.SUCCESS(
            'Imported Telangana/Andhra Pradesh geography CSV demo data: '
            f"{counts['countries']} countries, {counts['states']} states, "
            f"{counts['districts']} districts, {counts['cities']} cities, "
            f"{counts['localities']} localities, {counts['stops']} bus stops."
        ))
        self.stdout.write(
            'All imported records are DEMO_DATA, UNVERIFIED, and NOT APPROVED.'
        )

    @staticmethod
    def _get_unverified(model, lookup, defaults):
        obj = model.objects.filter(**lookup).first()
        if obj is not None:
            if not obj.is_verified:
                for field, value in defaults.items():
                    setattr(obj, field, value)
                obj.is_active = True
                obj.provenance = DEMO_MARKER
                obj.provenance_name = DEMO_SOURCE_NAME
                obj.verification_notes = DEMO_NOTES
                obj.save()
            return obj, False
        obj = model.objects.create(
            **defaults,
            is_active=True,
            is_verified=False,
            verified_by=None,
            verified_at=None,
            provenance=DEMO_MARKER,
            provenance_name=DEMO_SOURCE_NAME,
            verification_notes=DEMO_NOTES,
        )
        return obj, True
