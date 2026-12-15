import csv
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator
from django.db import IntegrityError, transaction

from apps.geography.models import BusStop, City, District, Locality, State


CSV_COLUMNS = (
    'record_type',
    'state_name',
    'state_code',
    'district_name',
    'city_name',
    'city_kind',
    'locality_name',
    'locality_kind',
    'stop_name',
    'stop_code',
    'latitude',
    'longitude',
    'is_pickup',
    'provenance',
    'provenance_name',
    'verification_notes',
    'gps_provenance',
    'gps_source_name',
    'verification_status',
)

RECORD_ORDER = {
    'state': 0,
    'district': 1,
    'city': 2,
    'locality': 3,
    'stop': 4,
}


class Command(BaseCommand):
    help = 'Import sourced geography candidates from a CSV file without verifying them.'

    def add_arguments(self, parser):
        parser.add_argument('csv_file', help='Path to a UTF-8 CSV source file.')

    def handle(self, *args, **options):
        csv_file = options['csv_file']
        try:
            with open(csv_file, newline='', encoding='utf-8-sig') as source_file:
                reader = csv.DictReader(source_file)
                self._validate_header(reader.fieldnames)
                rows = []
                for row in reader:
                    line_number = reader.line_num
                    if None in row:
                        raise CommandError(
                            f'CSV row {line_number}: more values than the header columns.'
                        )
                    if not any((value or '').strip() for value in row.values()):
                        continue
                    rows.append((line_number, self._validate_row(row, line_number)))
        except OSError as exc:
            raise CommandError(f'Could not read geography CSV: {exc}') from exc

        if not rows:
            raise CommandError('The geography CSV contains no data rows.')

        rows.sort(key=lambda item: RECORD_ORDER[item[1]['record_type']])
        counts = {'created': 0, 'updated': 0, 'unchanged': 0, 'preserved': 0}
        try:
            with transaction.atomic():
                for line_number, row in rows:
                    outcome = self._import_row(row, line_number)
                    counts[outcome] += 1
        except (DjangoValidationError, IntegrityError) as exc:
            raise CommandError(f'Geography import rolled back: {exc}') from exc

        self.stdout.write(
            self.style.SUCCESS(
                'Import complete: '
                f"{counts['created']} created, {counts['updated']} updated, "
                f"{counts['unchanged']} unchanged, {counts['preserved']} verified records preserved."
            )
        )

    def _validate_header(self, fieldnames):
        if not fieldnames:
            raise CommandError('The geography CSV is missing its header row.')
        duplicates = {name for name in fieldnames if fieldnames.count(name) > 1}
        if duplicates:
            raise CommandError(f'Duplicate CSV columns: {", ".join(sorted(duplicates))}.')
        missing = set(CSV_COLUMNS) - set(fieldnames)
        if missing:
            raise CommandError(f'Missing CSV columns: {", ".join(sorted(missing))}.')
        unexpected = set(fieldnames) - set(CSV_COLUMNS)
        if unexpected:
            raise CommandError(f'Unexpected CSV columns: {", ".join(sorted(unexpected))}.')

    @staticmethod
    def _text(row, field, line_number, *, required=False, max_length=None):
        value = (row.get(field) or '').strip()
        if required and not value:
            raise CommandError(f'CSV row {line_number}: {field} is required.')
        if max_length and len(value) > max_length:
            raise CommandError(
                f'CSV row {line_number}: {field} must be at most {max_length} characters.'
            )
        return value

    def _url(self, value, field, line_number):
        source = (value or '').strip()
        if not source:
            raise CommandError(f'CSV row {line_number}: {field} is required.')
        if len(source) > 300:
            raise CommandError(f'CSV row {line_number}: {field} must be at most 300 characters.')
        try:
            URLValidator(schemes=['http', 'https'])(source)
        except DjangoValidationError as exc:
            raise CommandError(
                f'CSV row {line_number}: {field} must be an HTTP or HTTPS URL.'
            ) from exc
        return source

    def _validate_row(self, row, line_number):
        record_type = self._text(row, 'record_type', line_number, required=True).lower()
        if record_type not in RECORD_ORDER:
            raise CommandError(
                f'CSV row {line_number}: record_type must be one of '
                f'{", ".join(RECORD_ORDER)}.'
            )
        verification_status = self._text(
            row,
            'verification_status',
            line_number,
            required=True,
        ).upper()
        if verification_status != 'UNVERIFIED':
            raise CommandError(
                f'CSV row {line_number}: imports must use UNVERIFIED status; '
                'use the administrator verification workflow after review.'
            )

        validated = {
            'record_type': record_type,
            'state_name': self._text(row, 'state_name', line_number, required=True, max_length=120),
            'state_code': self._text(row, 'state_code', line_number, required=True, max_length=10).upper(),
            'provenance': self._url(row.get('provenance'), 'provenance', line_number),
            'provenance_name': self._text(
                row,
                'provenance_name',
                line_number,
                required=True,
                max_length=150,
            ),
            'verification_notes': self._text(
                row,
                'verification_notes',
                line_number,
                required=True,
                max_length=4000,
            ),
            'latitude': None,
            'longitude': None,
            'gps_provenance': '',
            'gps_source_name': '',
        }

        if record_type in ('district', 'city', 'locality', 'stop'):
            validated['district_name'] = self._text(
                row,
                'district_name',
                line_number,
                required=True,
                max_length=120,
            )
        if record_type in ('city', 'locality', 'stop'):
            validated['city_name'] = self._text(
                row,
                'city_name',
                line_number,
                required=True,
                max_length=150,
            )
            validated['city_kind'] = self._choice(
                row,
                'city_kind',
                City.LocationKind,
                line_number,
            )
        if record_type == 'locality' or (
            record_type == 'stop' and (row.get('locality_name') or '').strip()
        ):
            validated['locality_name'] = self._text(
                row,
                'locality_name',
                line_number,
                required=True,
                max_length=180,
            )
            validated['locality_kind'] = self._choice(
                row,
                'locality_kind',
                Locality.LocalityKind,
                line_number,
            )
        if record_type == 'stop':
            validated['stop_name'] = self._text(
                row,
                'stop_name',
                line_number,
                required=True,
                max_length=180,
            )
            validated['stop_code'] = self._text(row, 'stop_code', line_number, max_length=40)
            validated['is_pickup'] = self._boolean(row, 'is_pickup', line_number)

        latitude = self._text(row, 'latitude', line_number)
        longitude = self._text(row, 'longitude', line_number)
        gps_provenance = self._text(row, 'gps_provenance', line_number)
        gps_source_name = self._text(row, 'gps_source_name', line_number, max_length=150)
        if bool(latitude) != bool(longitude):
            raise CommandError(
                f'CSV row {line_number}: latitude and longitude must be supplied together.'
            )
        has_coordinates = bool(latitude and longitude)
        coordinates_supported = record_type in ('city', 'locality', 'stop')
        if has_coordinates and not coordinates_supported:
            raise CommandError(
                f'CSV row {line_number}: {record_type} records do not support coordinates.'
            )
        if has_coordinates:
            try:
                validated['latitude'] = Decimal(latitude)
                validated['longitude'] = Decimal(longitude)
            except InvalidOperation as exc:
                raise CommandError(f'CSV row {line_number}: coordinates must be decimal numbers.') from exc
            if not validated['latitude'].is_finite() or not validated['longitude'].is_finite():
                raise CommandError(f'CSV row {line_number}: coordinates must be finite numbers.')
            if not gps_provenance or not gps_source_name:
                raise CommandError(
                    f'CSV row {line_number}: coordinates require GPS source URL and source name.'
                )
            validated['gps_provenance'] = self._url(
                gps_provenance,
                'gps_provenance',
                line_number,
            )
            validated['gps_source_name'] = gps_source_name
        elif gps_provenance or gps_source_name:
            raise CommandError(
                f'CSV row {line_number}: GPS provenance is only valid when coordinates are supplied.'
            )
        if has_coordinates and (
            validated['latitude'] < -90
            or validated['latitude'] > 90
            or validated['longitude'] < -180
            or validated['longitude'] > 180
        ):
            raise CommandError(f'CSV row {line_number}: coordinates are outside valid GPS ranges.')
        return validated

    def _choice(self, row, field, choices, line_number):
        value = self._text(row, field, line_number, required=True).upper()
        if value not in choices.values:
            raise CommandError(
                f'CSV row {line_number}: {field} must be one of {", ".join(choices.values)}.'
            )
        return value

    def _boolean(self, row, field, line_number):
        value = self._text(row, field, line_number).lower()
        if not value:
            return False
        if value not in ('true', 'false'):
            raise CommandError(f'CSV row {line_number}: {field} must be true or false.')
        return value == 'true'

    @staticmethod
    def _one_or_none(queryset, label, line_number):
        matches = list(queryset[:2])
        if len(matches) > 1:
            raise CommandError(f'CSV row {line_number}: {label} matches multiple existing records.')
        return matches[0] if matches else None

    def _state(self, row, line_number):
        by_name = self._one_or_none(
            State.objects.filter(name__iexact=row['state_name']),
            'state name',
            line_number,
        )
        by_code = self._one_or_none(
            State.objects.filter(code__iexact=row['state_code']),
            'state code',
            line_number,
        )
        if by_name and by_code and by_name.pk != by_code.pk:
            raise CommandError(
                f'CSV row {line_number}: state name and code identify different records.'
            )
        return by_code or by_name

    def _parent(self, model, **filters):
        return model.objects.filter(**filters).first()

    def _upsert(self, model, lookup, defaults, line_number, identity_fields):
        matches = model.objects.filter(**lookup)
        existing = self._one_or_none(matches, model.__name__, line_number)
        if existing is None:
            obj = model(**{**lookup, **defaults})
            obj.is_verified = False
            obj.verified_by = None
            obj.verified_at = None
            if isinstance(obj, BusStop):
                obj.is_approved_pickup = False
            obj.full_clean()
            obj.save()
            return 'created'

        if existing.is_verified:
            if any(getattr(existing, field) != defaults[field] for field in identity_fields):
                raise CommandError(
                    f'CSV row {line_number}: source identity conflicts with verified '
                    f'{model.__name__} #{existing.pk}; record was not changed.'
                )
            self.stderr.write(
                f'CSV row {line_number}: preserving verified {model.__name__} #{existing.pk}.'
            )
            return 'preserved'

        changed = (
            any(getattr(existing, field) != value for field, value in defaults.items())
            or existing.is_verified
            or existing.verified_by_id is not None
            or existing.verified_at is not None
        )
        if isinstance(existing, BusStop):
            changed = changed or existing.is_approved_pickup
        if not changed:
            return 'unchanged'

        for field, value in defaults.items():
            setattr(existing, field, value)
        existing.is_verified = False
        existing.verified_by = None
        existing.verified_at = None
        if isinstance(existing, BusStop):
            existing.is_approved_pickup = False
        existing.full_clean()
        existing.save()
        return 'updated'

    def _import_row(self, row, line_number):
        record_type = row['record_type']
        base = {
            'provenance': row['provenance'],
            'provenance_name': row['provenance_name'],
            'verification_notes': row['verification_notes'],
            'is_verified': False,
            'verified_by': None,
            'verified_at': None,
        }
        coordinates = {
            'latitude': row['latitude'],
            'longitude': row['longitude'],
            'gps_provenance': row['gps_provenance'],
            'gps_source_name': row['gps_source_name'],
        }
        state = self._state(row, line_number)
        if record_type == 'state':
            return self._upsert(
                State,
                {'pk': state.pk} if state else {},
                {'name': row['state_name'], 'code': row['state_code'], **base},
                line_number,
                ('name', 'code'),
            )
        if state is None:
            raise CommandError(
                f'CSV row {line_number}: import the state before its child records.'
            )
        if record_type == 'district':
            district = self._parent(
                District,
                state=state,
                name__iexact=row['district_name'],
            )
            return self._upsert(
                District,
                {'pk': district.pk} if district else {'state': state, 'name': row['district_name']},
                {'name': row['district_name'], 'state': state, **base},
                line_number,
                ('name',),
            )

        district = self._parent(
            District,
            state=state,
            name__iexact=row['district_name'],
        )
        if district is None:
            raise CommandError(
                f'CSV row {line_number}: district must exist before its child records.'
            )
        city = None
        if record_type in ('city', 'locality', 'stop'):
            city = self._parent(
                City,
                district=district,
                name__iexact=row['city_name'],
                kind=row['city_kind'],
            )
        if record_type == 'city':
            return self._upsert(
                City,
                {'pk': city.pk} if city else {
                    'district': district,
                    'name': row['city_name'],
                    'kind': row['city_kind'],
                },
                {
                    'district': district,
                    'name': row['city_name'],
                    'kind': row['city_kind'],
                    **coordinates,
                    **base,
                },
                line_number,
                ('name', 'district', 'kind'),
            )
        if city is None:
            raise CommandError(f'CSV row {line_number}: city must exist before its child records.')

        if record_type == 'locality':
            locality = self._parent(
                Locality,
                city=city,
                name__iexact=row['locality_name'],
                kind=row['locality_kind'],
            )
            return self._upsert(
                Locality,
                {'pk': locality.pk} if locality else {
                    'city': city,
                    'name': row['locality_name'],
                    'kind': row['locality_kind'],
                },
                {
                    'city': city,
                    'name': row['locality_name'],
                    'kind': row['locality_kind'],
                    **coordinates,
                    **base,
                },
                line_number,
                ('name', 'city', 'kind'),
            )

        locality = None
        if row.get('locality_name'):
            locality = self._parent(
                Locality,
                city=city,
                name__iexact=row['locality_name'],
                kind=row['locality_kind'],
            )
            if locality is None:
                raise CommandError(
                    f'CSV row {line_number}: locality must exist before its bus stop.'
                )
        stop_filters = {'city': city}
        stop_name = BusStop.objects.filter(city=city, name__iexact=row['stop_name'])
        by_name = self._one_or_none(stop_name, 'bus stop name', line_number)
        by_code = None
        if row['stop_code']:
            by_code = self._one_or_none(
                BusStop.objects.filter(city=city, code__iexact=row['stop_code']),
                'bus stop code',
                line_number,
            )
        if by_name and by_code and by_name.pk != by_code.pk:
            raise CommandError(
                f'CSV row {line_number}: bus stop name and code identify different records.'
            )
        stop = by_code or by_name
        if stop:
            stop_filters = {'pk': stop.pk}
        else:
            stop_filters['name'] = row['stop_name']
        return self._upsert(
            BusStop,
            stop_filters,
            {
                'city': city,
                'locality': locality,
                'name': row['stop_name'],
                'code': row['stop_code'],
                **coordinates,
                'is_pickup': row['is_pickup'],
                **base,
            },
            line_number,
            ('name', 'city', 'locality'),
        )
