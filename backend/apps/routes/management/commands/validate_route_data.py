import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator


DATA_DIR = Path(__file__).resolve().parents[4] / 'data' / 'routes'


class Command(BaseCommand):
    help = 'Validate local Stage 4 route JSON source files without changing the database.'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?', default=str(DATA_DIR))

    def handle(self, *args, **options):
        data_dir = Path(options['path']).resolve()
        records = {}
        for filename in ('routes.json', 'route_stops.json'):
            path = data_dir / filename
            if not path.is_file():
                raise CommandError(f'Missing route data file: {path}')
            try:
                with path.open('r', encoding='utf-8-sig') as handle:
                    value = json.load(handle)
            except json.JSONDecodeError as exc:
                raise CommandError(f'{filename}: invalid JSON: {exc}') from exc
            if not isinstance(value, list):
                raise CommandError(f'{filename}: top-level JSON value must be a list.')
            records[filename] = value

        route_ids = set()
        for index, route in enumerate(records['routes.json'], start=1):
            required = (
                'unique_identifier', 'name', 'origin', 'destination',
                'provenance', 'provenance_name', 'verification_notes',
            )
            missing = [field for field in required if not str(route.get(field, '')).strip()]
            if missing:
                raise CommandError(
                    f'routes.json record {index}: missing {", ".join(missing)}.'
                )
            if route['origin'].strip().casefold() == route['destination'].strip().casefold():
                raise CommandError(
                    f'routes.json record {index}: origin and destination must be different.'
                )
            URLValidator(schemes=['http', 'https'])(route['provenance'])
            if route['unique_identifier'] in route_ids:
                raise CommandError(
                    f'routes.json record {index}: duplicate unique_identifier.'
                )
            route_ids.add(route['unique_identifier'])

            geometry = route.get('geometry')
            if geometry:
                if not isinstance(geometry, dict) or geometry.get('type') != 'LineString':
                    raise CommandError(
                        f'routes.json record {index}: geometry must be a GeoJSON LineString.'
                    )
                if not route.get('geometry_provenance') or not route.get('geometry_source_name'):
                    raise CommandError(
                        f'routes.json record {index}: geometry requires named source evidence.'
                    )
                URLValidator(schemes=['http', 'https'])(route['geometry_provenance'])
                coordinates = geometry.get('coordinates')
                if not isinstance(coordinates, list) or len(coordinates) < 2:
                    raise CommandError(
                        f'routes.json record {index}: LineString needs at least two coordinates.'
                    )
                for point in coordinates:
                    if (
                        not isinstance(point, list)
                        or len(point) != 2
                        or not isinstance(point[0], (int, float))
                        or not isinstance(point[1], (int, float))
                        or isinstance(point[0], bool)
                        or isinstance(point[1], bool)
                        or not -180 <= point[0] <= 180
                        or not -90 <= point[1] <= 90
                    ):
                        raise CommandError(
                            f'routes.json record {index}: invalid longitude/latitude point.'
                        )

        stop_counts = {}
        for index, stop in enumerate(records['route_stops.json'], start=1):
            for field in ('route_unique_identifier', 'sequence'):
                if field not in stop:
                    raise CommandError(
                        f'route_stops.json record {index}: missing {field}.'
                    )
            if not stop.get('geography_stop_code') and not stop.get('geography_stop_id'):
                raise CommandError(
                    f'route_stops.json record {index}: geography_stop_code or geography_stop_id is required.'
                )
            if not isinstance(stop['sequence'], int) or stop['sequence'] < 1:
                raise CommandError(
                    f'route_stops.json record {index}: sequence must be a positive integer.'
                )
            route_id = stop['route_unique_identifier']
            stop_counts[route_id] = stop_counts.get(route_id, 0) + 1
        for route_id in stop_counts:
            if route_id not in route_ids:
                raise CommandError(
                    f'route_stops.json: unknown route_unique_identifier {route_id}.'
                )

        self.stdout.write(self.style.SUCCESS(
            f'Validated {len(route_ids)} routes and '
            f'{len(records["route_stops.json"])} route-stop records.'
        ))
