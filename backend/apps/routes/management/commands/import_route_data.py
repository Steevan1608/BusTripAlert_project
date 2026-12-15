import json
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geography.models import BusStop
from apps.routes.models import Route, RouteStop


DATA_DIR = Path(__file__).resolve().parents[4] / 'data' / 'routes'


class Command(BaseCommand):
    help = 'Repeatably import sourced Stage 4 route JSON candidates without approval.'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?', default=str(DATA_DIR))

    @transaction.atomic
    def handle(self, *args, **options):
        data_dir = Path(options['path']).resolve()
        paths = {name: data_dir / name for name in ('routes.json', 'route_stops.json')}
        data = {}
        for name, path in paths.items():
            if not path.is_file():
                raise CommandError(f'Missing route data file: {path}')
            try:
                with path.open('r', encoding='utf-8-sig') as handle:
                    value = json.load(handle)
            except json.JSONDecodeError as exc:
                raise CommandError(f'{name}: invalid JSON: {exc}') from exc
            if not isinstance(value, list):
                raise CommandError(f'{name}: top-level JSON value must be a list.')
            data[name] = value

        call_command('validate_route_data', str(data_dir), verbosity=0)
        routes = {}
        created_routes = updated_routes = preserved_routes = 0
        for row in data['routes.json']:
            lookup = {'unique_identifier': row['unique_identifier']}
            defaults = {
                'name': row['name'],
                'origin': row['origin'],
                'destination': row['destination'],
                'distance_km': row.get('distance_km'),
                'estimated_duration_minutes': row.get('estimated_duration_minutes'),
                'approval_status': Route.ApprovalStatus.DRAFT,
                'verification_status': 'UNVERIFIED',
                'provenance': row['provenance'],
                'provenance_name': row['provenance_name'],
                'verification_notes': row['verification_notes'],
                'geometry': row.get('geometry') or {},
                'geometry_provenance': row.get('geometry_provenance', ''),
                'geometry_source_name': row.get('geometry_source_name', ''),
                'is_active': True,
            }
            route, created = Route.objects.get_or_create(**lookup, defaults=defaults)
            routes[row['unique_identifier']] = route
            if created:
                created_routes += 1
            elif not route.verified_by_id:
                for field, value in defaults.items():
                    setattr(route, field, value)
                route.save()
                updated_routes += 1
            else:
                preserved_routes += 1

        created_stops = updated_stops = preserved_stops = 0
        for row in data['route_stops.json']:
            route = routes[row['route_unique_identifier']]
            stop = None
            if row.get('geography_stop_id'):
                stop = BusStop.objects.filter(pk=row['geography_stop_id']).first()
            elif row.get('geography_stop_code'):
                stop = BusStop.objects.filter(code=row['geography_stop_code']).first()
            if stop is None:
                raise CommandError(
                    f"Route {route.unique_identifier}: geography stop "
                    f"{row.get('geography_stop_code') or row.get('geography_stop_id')} was not found."
                )
            defaults = {
                'geography_stop': stop,
                'name': stop.name,
                'latitude': stop.latitude,
                'longitude': stop.longitude,
                'gps_status': 'UNKNOWN',
                'is_verified': False,
                'verified_by': None,
                'verified_at': None,
                'verification_status': 'UNVERIFIED',
                'provenance': '',
                'provenance_name': '',
                'verification_notes': '',
                'is_boarding_point': bool(row.get('is_boarding_point', True)),
                'estimated_arrival_offset_minutes': int(row.get('estimated_arrival_offset_minutes', 0)),
                'is_active': True,
            }
            route_stop, created = RouteStop.objects.get_or_create(
                route=route,
                sequence=row['sequence'],
                defaults=defaults,
            )
            if created:
                created_stops += 1
            elif not route_stop.is_verified:
                for field, value in defaults.items():
                    setattr(route_stop, field, value)
                route_stop.save()
                updated_stops += 1
            else:
                preserved_stops += 1

        self.stdout.write(self.style.SUCCESS(
            f'Route import complete: {created_routes} routes created, '
            f'{updated_routes} updated, {preserved_routes} verified preserved; '
            f'{created_stops} stops created, {updated_stops} updated, '
            f'{preserved_stops} verified stops preserved.'
        ))
