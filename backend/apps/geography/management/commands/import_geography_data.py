import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.core.validators import URLValidator

from apps.geography.models import BusStop, City, Country, District, Locality, State


DATA_DIR = Path(__file__).resolve().parents[4] / 'data' / 'geography'
FILES = (
    'countries.json', 'states.json', 'districts.json', 'cities.json',
    'towns.json', 'villages.json', 'localities.json', 'bus_stops.json',
)


class Command(BaseCommand):
    help = 'Repeatably import sourced Stage 3 geography JSON candidates without verification.'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?', default=str(DATA_DIR))

    @transaction.atomic
    def handle(self, *args, **options):
        data_dir = Path(options['path']).resolve()
        data = {}
        for filename in FILES:
            path = data_dir / filename
            if not path.is_file():
                raise CommandError(f'Missing geography data file: {path}')
            try:
                with path.open('r', encoding='utf-8-sig') as handle:
                    value = json.load(handle)
            except json.JSONDecodeError as exc:
                raise CommandError(f'{filename}: invalid JSON: {exc}') from exc
            if not isinstance(value, list):
                raise CommandError(f'{filename}: top-level JSON value must be a list.')
            data[filename] = value

        call = __import__(
            'django.core.management',
            fromlist=['call_command'],
        ).call_command
        call('validate_geography_data', str(data_dir), verbosity=0)

        counts = {'created': 0, 'updated': 0, 'preserved': 0}
        country_map = {}
        for row in data['countries.json']:
            obj, created = self._candidate(Country, {'code': row['code'].upper()}, row)
            if created:
                counts['created'] += 1
            else:
                counts['preserved' if obj.is_verified else 'updated'] += 1
            country_map[row['code'].upper()] = obj

        state_map = {}
        for row in data['states.json']:
            country = country_map.get(str(row.get('country_code', '')).upper())
            obj, created = self._candidate(
                State,
                {'code': row['code'].upper()},
                row,
                extra={'country': country} if country else {},
            )
            if created:
                counts['created'] += 1
            else:
                counts['preserved' if obj.is_verified else 'updated'] += 1
            state_map[row['code'].upper()] = obj

        district_map = {}
        for row in data['districts.json']:
            state = state_map.get(str(row['state_code']).upper())
            if state is None:
                raise CommandError(f"Unknown state_code in district: {row['name']}")
            obj, created = self._candidate(
                District,
                {'state': state, 'name__iexact': row['name']},
                row,
            )
            if created:
                counts['created'] += 1
            else:
                counts['preserved' if obj.is_verified else 'updated'] += 1
            district_map[row['code'] if 'code' in row else row['name']] = obj

        city_map = {}
        for filename, kind in (
            ('cities.json', City.LocationKind.CITY),
            ('towns.json', City.LocationKind.TOWN),
            ('villages.json', City.LocationKind.VILLAGE),
        ):
            for row in data[filename]:
                district = district_map.get(row['district'])
                if district is None:
                    district = District.objects.filter(name__iexact=row['district']).select_related('state').first()
                if district is None:
                    raise CommandError(f"Unknown district in {filename}: {row['district']}")
                obj, created = self._candidate(
                    City,
                    {'district': district, 'name__iexact': row['name'], 'kind': kind},
                    row,
                    extra={'kind': kind},
                )
                if created:
                    counts['created'] += 1
                else:
                    counts['preserved' if obj.is_verified else 'updated'] += 1
                city_map[row.get('code', row['name'])] = obj

        locality_map = {}
        for row in data['localities.json']:
            city = city_map.get(row['city'])
            if city is None:
                city = City.objects.filter(name__iexact=row['city']).first()
            if city is None:
                raise CommandError(f"Unknown city in locality: {row['name']}")
            obj, created = self._candidate(
                Locality,
                {'city': city, 'name__iexact': row['name'], 'kind': row.get('kind', Locality.LocalityKind.LOCALITY)},
                row,
            )
            if created:
                counts['created'] += 1
            else:
                counts['preserved' if obj.is_verified else 'updated'] += 1
            locality_map[row.get('code', row['name'])] = obj

        for row in data['bus_stops.json']:
            city = city_map.get(row['city'])
            if city is None:
                city = City.objects.filter(name__iexact=row['city']).first()
            if city is None:
                raise CommandError(f"Unknown city in bus stop: {row['name']}")
            locality = None
            if row.get('locality'):
                locality = locality_map.get(row['locality'])
                if locality is None:
                    locality = Locality.objects.filter(city=city, name__iexact=row['locality']).first()
            obj, created = self._candidate(
                BusStop,
                {'city': city, 'name__iexact': row['name']},
                row,
                extra={
                    'city': city,
                    'locality': locality,
                    'code': row.get('code', ''),
                    'is_pickup': bool(row.get('is_pickup', False)),
                },
            )
            if created:
                counts['created'] += 1
            else:
                counts['preserved' if obj.is_verified else 'updated'] += 1

        self.stdout.write(self.style.SUCCESS(
            f"Geography import complete: {counts['created']} created, "
            f"{counts['updated']} updated, {counts['preserved']} verified records preserved."
        ))

    @staticmethod
    def _candidate(model, lookup, row, extra=None):
        defaults = {
            'is_active': True,
            'is_verified': False,
            'provenance': row['provenance'],
            'provenance_name': row['provenance_name'],
            'verification_notes': row['verification_notes'],
            'rejection_reason': '',
        }
        if row.get('name'):
            defaults['name'] = row['name']
        if row.get('code'):
            defaults['code'] = row['code'].upper()
        if 'latitude' in row:
            defaults['latitude'] = row.get('latitude')
            defaults['longitude'] = row.get('longitude')
            defaults['gps_provenance'] = row.get('gps_provenance', '')
            defaults['gps_source_name'] = row.get('gps_source_name', '')
        if extra:
            defaults.update(extra)
        obj, created = model.objects.get_or_create(**lookup, defaults=defaults)
        if created:
            return obj, True
        if not obj.is_verified:
            for field, value in defaults.items():
                setattr(obj, field, value)
            obj.save()
        return obj, False
