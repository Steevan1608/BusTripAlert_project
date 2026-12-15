import csv
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.buses.models import Bus
from apps.geography.models import BusStop, City, District, State
from apps.notifications.models import TripAlert
from apps.operators.models import OperatorProfile
from apps.routes.models import Route, RouteStop, TripSchedule


GTFS_MARKER = 'GTFS_DEMO_DATA'
GTFS_NOTES = 'Synthetic GTFS development data. UNVERIFIED and NOT APPROVED.'
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[4] / 'data' / 'sample_gtfs'


def read_csv(path):
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise CommandError(f'{path.name} has no CSV header.')
        return list(reader)


def coordinate(value):
    return Decimal(value).quantize(Decimal('0.000001'))


def aware_datetime(day, value):
    parsed = datetime.strptime(value, '%H:%M:%S').time()
    return timezone.make_aware(
        datetime.combine(day, parsed),
        timezone.get_current_timezone(),
    )


class Command(BaseCommand):
    help = 'Import the bundled sample GTFS CSV data as unverified demo records.'

    def add_arguments(self, parser):
        parser.add_argument(
            'path',
            nargs='?',
            default=str(DEFAULT_DATA_DIR),
            help='Directory containing the GTFS-style CSV files.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        data_dir = Path(options['path']).resolve()
        required = (
            'agency.csv', 'routes.csv', 'stops.csv', 'trips.csv',
            'stop_times.csv', 'calendar.csv', 'alerts.csv',
        )
        missing = [name for name in required if not (data_dir / name).is_file()]
        if missing:
            raise CommandError(f'Missing GTFS CSV files: {", ".join(missing)}')

        agency_rows = read_csv(data_dir / 'agency.csv')
        route_rows = read_csv(data_dir / 'routes.csv')
        stop_rows = read_csv(data_dir / 'stops.csv')
        trip_rows = read_csv(data_dir / 'trips.csv')
        stop_time_rows = read_csv(data_dir / 'stop_times.csv')
        alert_rows = read_csv(data_dir / 'alerts.csv')

        if len(agency_rows) != 1:
            raise CommandError('agency.csv must contain exactly one agency.')

        agency = agency_rows[0]
        email = f"gtfs-{agency['agency_id'].lower()}@example.com"
        operator_user, _ = User.objects.get_or_create(
            email=email,
            defaults={
                'name': agency['agency_name'],
                'role': User.Role.OPERATOR,
                'is_active': True,
            },
        )
        if not operator_user.has_usable_password():
            operator_user.set_unusable_password()
            operator_user.save(update_fields=['password'])

        operator, _ = OperatorProfile.objects.get_or_create(
            user=operator_user,
            defaults={
                'company_name': agency['agency_name'],
                'license_number': f"GTFS-DEMO-{agency['agency_id']}",
                'approval_status': OperatorProfile.ApprovalStatus.PENDING,
            },
        )

        state, _ = State.objects.get_or_create(
            code='GTFS-DEMO',
            defaults={
                'name': 'GTFS Demo State',
                'is_active': True,
                'is_verified': False,
                'provenance': GTFS_MARKER,
                'provenance_name': 'Bundled sample GTFS dataset',
                'verification_notes': GTFS_NOTES,
            },
        )
        district, _ = District.objects.get_or_create(
            state=state,
            name='GTFS Demo District',
            defaults={
                'is_active': True,
                'is_verified': False,
                'provenance': GTFS_MARKER,
                'provenance_name': 'Bundled sample GTFS dataset',
                'verification_notes': GTFS_NOTES,
            },
        )
        city, _ = City.objects.get_or_create(
            district=district,
            name='GTFS Demo City',
            kind=City.LocationKind.CITY,
            defaults={
                'is_active': True,
                'is_verified': False,
                'latitude': coordinate('28.613900'),
                'longitude': coordinate('77.209000'),
                'gps_provenance': GTFS_MARKER,
                'gps_source_name': 'Bundled sample GTFS dataset',
                'provenance': GTFS_MARKER,
                'provenance_name': 'Bundled sample GTFS dataset',
                'verification_notes': GTFS_NOTES,
            },
        )

        stop_map = {}
        for row in stop_rows:
            stop, created = BusStop.objects.get_or_create(
                city=city,
                code=f"GTFS-{row['stop_id']}",
                defaults={
                    'name': row['stop_name'],
                    'latitude': coordinate(row['stop_lat']),
                    'longitude': coordinate(row['stop_lon']),
                    'gps_provenance': GTFS_MARKER,
                    'gps_source_name': 'Bundled sample GTFS dataset',
                    'is_pickup': True,
                    'is_approved_pickup': False,
                    'is_active': True,
                    'is_verified': False,
                    'provenance': GTFS_MARKER,
                    'provenance_name': 'Bundled sample GTFS dataset',
                    'verification_notes': GTFS_NOTES,
                },
            )
            if not created:
                stop.name = row['stop_name']
                stop.latitude = coordinate(row['stop_lat'])
                stop.longitude = coordinate(row['stop_lon'])
                stop.save(update_fields=['name', 'latitude', 'longitude', 'updated_at'])
            stop_map[row['stop_id']] = stop

        bus_map = {}
        for route_row in route_rows:
            short_name = route_row['route_short_name']
            bus, _ = Bus.objects.get_or_create(
                registration_number=f"GTFS-{short_name}",
                defaults={
                    'operator': operator,
                    'name': f"GTFS Bus {short_name}",
                    'bus_type': Bus.BusType.NON_AC,
                    'total_seats': 40,
                    'status': Bus.Status.ACTIVE,
                    'is_active': True,
                },
            )
            bus_map[route_row['route_id']] = bus

        route_map = {}
        endpoint_names = {
            'R1': ('Central Station', 'Airport Terminal'),
            'R2': ('University Gate', 'City Mall'),
        }
        for row in route_rows:
            identifier = f"GTFS-{row['route_id']}"
            origin, destination = endpoint_names.get(
                row['route_id'],
                ('GTFS Demo Origin', 'GTFS Demo Destination'),
            )
            route, created = Route.objects.get_or_create(
                unique_identifier=identifier,
                defaults={
                    'operator': operator,
                    'name': row['route_long_name'],
                    'origin': origin,
                    'destination': destination,
                    'approval_status': Route.ApprovalStatus.DRAFT,
                    'verification_status': 'UNVERIFIED',
                    'provenance': GTFS_MARKER,
                    'provenance_name': 'Bundled sample GTFS dataset',
                    'verification_notes': GTFS_NOTES,
                    'is_active': True,
                },
            )
            if not created:
                route.name = row['route_long_name']
                route.origin = origin
                route.destination = destination
                route.save(update_fields=['name', 'origin', 'destination', 'updated_at'])
            route_map[row['route_id']] = route

        trip_stop_sequences = {}
        for row in stop_time_rows:
            trip_stop_sequences.setdefault(row['trip_id'], []).append(row)

        for trip_id, rows in trip_stop_sequences.items():
            trip_row = next((row for row in trip_rows if row['trip_id'] == trip_id), None)
            if not trip_row:
                raise CommandError(f'Trip {trip_id} is missing from trips.csv.')
            route = route_map[trip_row['route_id']]
            ordered_rows = sorted(rows, key=lambda item: int(item['stop_sequence']))
            for sequence, row in enumerate(ordered_rows, start=1):
                bus_stop = stop_map[row['stop_id']]
                RouteStop.objects.get_or_create(
                    route=route,
                    sequence=sequence,
                    defaults={
                        'geography_stop': bus_stop,
                        'name': bus_stop.name,
                        'latitude': bus_stop.latitude,
                        'longitude': bus_stop.longitude,
                        'gps_status': 'UNKNOWN',
                        'gps_provenance': GTFS_MARKER,
                        'gps_source_name': 'Bundled sample GTFS dataset',
                        'is_verified': False,
                        'verification_status': 'UNVERIFIED',
                        'provenance': GTFS_MARKER,
                        'provenance_name': 'Bundled sample GTFS dataset',
                        'verification_notes': GTFS_NOTES,
                        'is_boarding_point': True,
                        'estimated_arrival_offset_minutes': 0,
                        'is_active': True,
                    },
                )

        today = timezone.localdate()
        schedule_map = {}
        for trip_row in trip_rows:
            trip_times = sorted(
                trip_stop_sequences[trip_row['trip_id']],
                key=lambda item: int(item['stop_sequence']),
            )
            departure = aware_datetime(today, trip_times[0]['departure_time'])
            arrival = aware_datetime(today, trip_times[-1]['arrival_time'])
            if departure <= timezone.now():
                departure += timedelta(days=1)
                arrival += timedelta(days=1)

            route = route_map[trip_row['route_id']]
            bus = bus_map[trip_row['route_id']]
            schedule, _ = TripSchedule.objects.get_or_create(
                operator=operator,
                route=route,
                bus=bus,
                departure_at=departure,
                defaults={
                    'arrival_at': arrival,
                    'fare': Decimal('0.00'),
                    'status': TripSchedule.Status.SCHEDULED,
                },
            )
            schedule_map[trip_row['trip_id']] = schedule

        for row in alert_rows:
            route = route_map.get(row['route_id'])
            stop = stop_map.get(row['stop_id'])
            schedule = schedule_map.get(row['trip_id'])
            start = timezone.make_aware(
                datetime.strptime(row['start_time'], '%Y-%m-%d %H:%M:%S'),
                timezone.get_current_timezone(),
            )
            end = timezone.make_aware(
                datetime.strptime(row['end_time'], '%Y-%m-%d %H:%M:%S'),
                timezone.get_current_timezone(),
            )
            TripAlert.objects.update_or_create(
                alert_id=row['alert_id'],
                defaults={
                    'route': route,
                    'trip_schedule': schedule,
                    'trip_id': row['trip_id'],
                    'stop': stop,
                    'alert_type': row['alert_type'],
                    'message': row['message'],
                    'start_time': start,
                    'end_time': end,
                    'is_active': True,
                },
            )

        self.stdout.write(self.style.SUCCESS(
            f'Imported GTFS demo data: {len(route_map)} routes, '
            f'{len(stop_map)} stops, {len(trip_rows)} trips, {len(alert_rows)} alerts.'
        ))
        self.stdout.write(
            'Imported records are marked GTFS_DEMO_DATA, UNVERIFIED, and NOT APPROVED.'
        )
