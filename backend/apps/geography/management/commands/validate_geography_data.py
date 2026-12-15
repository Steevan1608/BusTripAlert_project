import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator


DATA_DIR = Path(__file__).resolve().parents[4] / 'data' / 'geography'
FILES = (
    'countries.json', 'states.json', 'districts.json', 'cities.json',
    'towns.json', 'villages.json', 'localities.json', 'bus_stops.json',
)


class Command(BaseCommand):
    help = 'Validate local Stage 3 geography JSON source files without changing the database.'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?', default=str(DATA_DIR))

    def handle(self, *args, **options):
        data_dir = Path(options['path']).resolve()
        count = 0
        for filename in FILES:
            path = data_dir / filename
            if not path.is_file():
                raise CommandError(f'Missing geography data file: {path}')
            try:
                with path.open('r', encoding='utf-8-sig') as handle:
                    records = json.load(handle)
            except json.JSONDecodeError as exc:
                raise CommandError(f'{filename}: invalid JSON: {exc}') from exc
            if not isinstance(records, list):
                raise CommandError(f'{filename}: top-level JSON value must be a list.')
            for index, record in enumerate(records, start=1):
                if not isinstance(record, dict):
                    raise CommandError(f'{filename} record {index}: must be an object.')
                if not str(record.get('name', '')).strip():
                    raise CommandError(f'{filename} record {index}: name is required.')
                self._validate_source(record, filename, index)
                if 'latitude' in record or 'longitude' in record:
                    self._validate_coordinates(record, filename, index)
                count += 1
        self.stdout.write(self.style.SUCCESS(
            f'Validated {count} geography source records in {data_dir}.'
        ))

    @staticmethod
    def _validate_source(record, filename, index):
        required = ('provenance', 'provenance_name', 'verification_notes')
        missing = [field for field in required if not str(record.get(field, '')).strip()]
        if missing:
            raise CommandError(
                f'{filename} record {index}: missing {", ".join(missing)}.'
            )
        URLValidator(schemes=['http', 'https'])(record['provenance'])
        if record.get('latitude') is not None:
            missing_gps = [
                field for field in ('gps_provenance', 'gps_source_name')
                if not str(record.get(field, '')).strip()
            ]
            if missing_gps:
                raise CommandError(
                    f'{filename} record {index}: coordinate records require '
                    f'{", ".join(missing_gps)}.'
                )
            URLValidator(schemes=['http', 'https'])(record['gps_provenance'])

    @staticmethod
    def _validate_coordinates(record, filename, index):
        latitude = record.get('latitude')
        longitude = record.get('longitude')
        if (latitude is None) != (longitude is None):
            raise CommandError(
                f'{filename} record {index}: latitude and longitude must be supplied together.'
            )
        if latitude is None:
            return
        try:
            lat = Decimal(str(latitude))
            lon = Decimal(str(longitude))
        except InvalidOperation as exc:
            raise CommandError(
                f'{filename} record {index}: coordinates must be decimal numbers.'
            ) from exc
        if not lat.is_finite() or not lon.is_finite() or not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            raise CommandError(
                f'{filename} record {index}: coordinates are outside valid latitude/longitude ranges.'
            )
