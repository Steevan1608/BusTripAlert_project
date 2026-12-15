from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geography.models import BusStop, City, District, Locality, State
from apps.routes.models import Route, RouteStop


DEMO_MARKER = 'DEMO_TEST_DATA'
DEMO_NAME = 'DEMO/DEVELOPMENT'
DEMO_NOTES = (
    'UNVERIFIED; NOT APPROVED. Synthetic local development/test record. '
    'No authoritative verification evidence was used.'
)
GPS_SOURCE_NAME = 'DEMO/DEVELOPMENT synthetic coordinates'

STATE_DATA = (
    ('Andhra Pradesh DEMO', 'DEMO-AP'),
    ('Telangana DEMO', 'DEMO-TG'),
)

DESTINATIONS = (
    ('Vijayawada', 'Krishna', 'CITY', '16.506174', '80.648015'),
    ('Guntur', 'Guntur', 'CITY', '16.306652', '80.436540'),
    ('Ongole', 'Prakasam', 'CITY', '15.505723', '80.049922'),
    ('Nellore', 'SPSR Nellore', 'CITY', '14.442599', '79.986456'),
    ('Tirupati', 'Tirupati', 'CITY', '13.628756', '79.419179'),
    ('Kurnool', 'Kurnool', 'CITY', '15.828126', '78.037279'),
    ('Anantapur', 'Anantapur', 'CITY', '14.681888', '77.600591'),
    ('Kadapa', 'YSR Kadapa', 'CITY', '14.467354', '78.824135'),
    ('Nandyal', 'Nandyal', 'TOWN', '15.477994', '78.483605'),
    ('Rajahmundry', 'East Godavari', 'CITY', '17.000538', '81.804034'),
    ('Kakinada', 'Kakinada', 'CITY', '16.989065', '82.247465'),
    ('Eluru', 'Eluru', 'CITY', '16.710660', '81.095241'),
    ('Visakhapatnam', 'Visakhapatnam', 'CITY', '17.686816', '83.218482'),
    ('Machilipatnam', 'Krishna', 'TOWN', '16.187466', '81.138880'),
    ('Tenali', 'Guntur', 'TOWN', '16.239690', '80.640011'),
)

HYDERABAD_LOCALITIES = (
    'Kukatpally',
    'Miyapur',
    'Ameerpet',
    'Secunderabad',
    'LB Nagar',
    'Dilsukhnagar',
    'Mehdipatnam',
    'Gachibowli',
    'Madhapur',
    'Kondapur',
    'Uppal',
    'Koti',
    'Abids',
    'Begumpet',
    'Tarnaka',
)

DEMO_DEFAULTS = {
    'is_verified': False,
    'is_active': True,
    'provenance': DEMO_MARKER,
    'provenance_name': DEMO_NAME,
    'verification_notes': DEMO_NOTES,
    'verified_by': None,
    'verified_at': None,
}


def _demo_record(model, lookup, defaults):
    record, created = model.objects.get_or_create(**lookup, defaults=defaults)
    if not created and record.provenance != DEMO_MARKER:
        raise CommandError(
            f'{model._meta.label} {record.pk} conflicts with the deterministic demo data. '
            'No existing non-demo record was changed.'
        )
    if not created:
        for field, value in defaults.items():
            setattr(record, field, value)
        record.save()
    return record


def _slug(value):
    return ''.join(character if character.isalnum() else '-' for character in value.upper()).strip('-')


def _coordinate(value):
    return Decimal(value).quantize(Decimal('0.000001'))


class Command(BaseCommand):
    help = 'Create idempotent, unverified local development geography and route data.'

    @transaction.atomic
    def handle(self, *args, **options):
        states = {}
        for name, code in STATE_DATA:
            states[name] = _demo_record(
                State,
                {'name__iexact': name},
                {
                    'name': name,
                    'code': code,
                    **DEMO_DEFAULTS,
                },
            )

        telangana = states['Telangana DEMO']
        andhra_pradesh = states['Andhra Pradesh DEMO']
        hyderabad_district = _demo_record(
            District,
            {'state': telangana, 'name__iexact': 'DEMO Hyderabad District'},
            {'name': 'DEMO Hyderabad District', **DEMO_DEFAULTS},
        )
        hyderabad = _demo_record(
            City,
            {
                'district': hyderabad_district,
                'name__iexact': 'Hyderabad',
                'kind': City.LocationKind.CITY,
            },
            {
                'name': 'Hyderabad',
                'kind': City.LocationKind.CITY,
                'latitude': _coordinate('17.385044'),
                'longitude': _coordinate('78.486671'),
                'gps_provenance': DEMO_MARKER,
                'gps_source_name': GPS_SOURCE_NAME,
                **DEMO_DEFAULTS,
            },
        )

        hyderabad_stops = []
        for index, name in enumerate(HYDERABAD_LOCALITIES, start=1):
            latitude = _coordinate(str(Decimal('17.380000') + Decimal(index) / 1000))
            longitude = _coordinate(str(Decimal('78.480000') + Decimal(index) / 1000))
            locality = _demo_record(
                Locality,
                {'city': hyderabad, 'name__iexact': name, 'kind': Locality.LocalityKind.LOCALITY},
                {
                    'name': name,
                    'kind': Locality.LocalityKind.LOCALITY,
                    'latitude': latitude,
                    'longitude': longitude,
                    'gps_provenance': DEMO_MARKER,
                    'gps_source_name': GPS_SOURCE_NAME,
                    **DEMO_DEFAULTS,
                },
            )
            hyderabad_stops.append(_demo_bus_stop(
                city=hyderabad,
                locality=locality,
                name=f'DEMO {name} Bus Stop',
                code=f'DEMO-HYD-{index:02d}',
                latitude=latitude,
                longitude=longitude,
            ))

        destination_stops = {}
        for name, district_name, kind, latitude, longitude in DESTINATIONS:
            district = _demo_record(
                District,
                {'state': andhra_pradesh, 'name__iexact': f'DEMO {district_name} District'},
                {'name': f'DEMO {district_name} District', **DEMO_DEFAULTS},
            )
            city = _demo_record(
                City,
                {'district': district, 'name__iexact': name, 'kind': kind},
                {
                    'name': name,
                    'kind': kind,
                    'latitude': _coordinate(latitude),
                    'longitude': _coordinate(longitude),
                    'gps_provenance': DEMO_MARKER,
                    'gps_source_name': GPS_SOURCE_NAME,
                    **DEMO_DEFAULTS,
                },
            )
            destination_stops[name] = _demo_bus_stop(
                city=city,
                locality=None,
                name=f'DEMO {name} Bus Stop',
                code=f'DEMO-{_slug(name)}-01',
                latitude=_coordinate(latitude),
                longitude=_coordinate(longitude),
            )

        for destination_name in destination_stops:
            self._seed_route(
                origin='Hyderabad',
                destination=destination_name,
                origin_stop=hyderabad_stops[0],
                destination_stop=destination_stops[destination_name],
                intermediate_stops=hyderabad_stops[1:14],
            )
            self._seed_route(
                origin=destination_name,
                destination='Hyderabad',
                origin_stop=destination_stops[destination_name],
                destination_stop=hyderabad_stops[0],
                intermediate_stops=hyderabad_stops[1:14],
            )

        self.stdout.write(self.style.SUCCESS(
            'DEVELOPMENT DATA READY - all seeded records are DEMO/DEVELOPMENT, '
            'UNVERIFIED, and NOT APPROVED.'
        ))
        self.stdout.write(
            f"States: {State.objects.filter(provenance=DEMO_MARKER).count()}; "
            f"districts: {District.objects.filter(provenance=DEMO_MARKER).count()}; "
            f"cities: {City.objects.filter(provenance=DEMO_MARKER).count()}; "
            f"localities: {Locality.objects.filter(provenance=DEMO_MARKER).count()}; "
            f"bus stops: {BusStop.objects.filter(provenance=DEMO_MARKER).count()}; "
            f"routes: {Route.objects.filter(provenance=DEMO_MARKER).count()}; "
            f"route-stop relationships: {RouteStop.objects.filter(provenance=DEMO_MARKER).count()}."
        )
        self.stdout.write(
            'No generated record is verified or approved. These records do not satisfy '
            'Stage 3 or Stage 4 verification requirements.'
        )

    @staticmethod
    def _seed_route(*, origin, destination, origin_stop, destination_stop, intermediate_stops):
        identifier = f'DEMO-{_slug(origin)}-TO-{_slug(destination)}'
        route_defaults = {
            'name': f'DEMO {origin} to {destination}',
            'origin': origin,
            'destination': destination,
            'distance_km': None,
            'estimated_duration_minutes': None,
            'approval_status': Route.ApprovalStatus.DRAFT,
            'verification_status': 'UNVERIFIED',
            'provenance': DEMO_MARKER,
            'provenance_name': DEMO_NAME,
            'verification_notes': DEMO_NOTES,
            'geometry': {},
            'verified_by': None,
            'verified_at': None,
            'geometry_provenance': '',
            'geometry_source_name': '',
            'geometry_verified_by': None,
            'geometry_verified_at': None,
            'is_active': True,
            'operator': None,
        }
        route, created = Route.objects.get_or_create(
            unique_identifier=identifier,
            defaults=route_defaults,
        )
        if not created and route.provenance != DEMO_MARKER:
            raise CommandError(
                f'Route {identifier} conflicts with a non-demo route. '
                'No existing non-demo record was changed.'
            )
        if not created:
            for field, value in route_defaults.items():
                setattr(route, field, value)
            route.save()

        ordered_geography_stops = [origin_stop, *intermediate_stops, destination_stop]
        if len(ordered_geography_stops) < 15:
            raise CommandError(f'Route {identifier} has fewer than 15 demo stops.')
        if len({stop.pk for stop in ordered_geography_stops}) != len(ordered_geography_stops):
            raise CommandError(f'Route {identifier} contains duplicate demo stops.')

        for sequence, geography_stop in enumerate(ordered_geography_stops, start=1):
            stop_defaults = {
                'geography_stop': geography_stop,
                'name': geography_stop.name,
                'latitude': geography_stop.latitude,
                'longitude': geography_stop.longitude,
                'gps_status': 'UNKNOWN',
                'gps_provenance': DEMO_MARKER,
                'gps_source_name': GPS_SOURCE_NAME,
                'is_verified': False,
                'verified_by': None,
                'verified_at': None,
                'verification_status': 'UNVERIFIED',
                'provenance': DEMO_MARKER,
                'provenance_name': DEMO_NAME,
                'verification_notes': DEMO_NOTES,
                'is_boarding_point': True,
                'estimated_arrival_offset_minutes': (sequence - 1) * 30,
                'is_active': True,
            }
            route_stop, stop_created = RouteStop.objects.get_or_create(
                route=route,
                sequence=sequence,
                defaults=stop_defaults,
            )
            if not stop_created and route_stop.provenance != DEMO_MARKER:
                raise CommandError(
                    f'Route stop {route_stop.pk} conflicts with non-demo data. '
                    'No existing non-demo record was changed.'
                )
            if not stop_created:
                for field, value in stop_defaults.items():
                    setattr(route_stop, field, value)
                route_stop.save()

def _demo_bus_stop(*, city, locality, name, code, latitude, longitude):
    defaults = {
        'city': city,
        'locality': locality,
        'name': name,
        'code': code,
        'latitude': latitude,
        'longitude': longitude,
        'gps_provenance': DEMO_MARKER,
        'gps_source_name': GPS_SOURCE_NAME,
        'is_pickup': True,
        'is_approved_pickup': False,
        **DEMO_DEFAULTS,
    }
    stop, created = BusStop.objects.get_or_create(
        city=city,
        name__iexact=name,
        defaults=defaults,
    )
    if not created and stop.provenance != DEMO_MARKER:
        raise CommandError(
            f'Bus stop "{name}" conflicts with a non-demo record. '
            'No existing non-demo record was changed.'
        )
    if not created:
        for field, value in defaults.items():
            setattr(stop, field, value)
        stop.save()
    return stop
