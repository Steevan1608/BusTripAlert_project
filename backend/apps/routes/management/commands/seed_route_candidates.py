from django.core.management.base import BaseCommand
from django.db import transaction

from apps.geography.models import BusStop, City
from apps.routes.models import Route, RouteStop


class Command(BaseCommand):
    help = (
        'Create unverified AP-to-Hyderabad route candidates. '
        'This command never creates stops, coordinates, geometry, or approvals.'
    )

    CANDIDATES = (
        'Vijayawada', 'Guntur', 'Ongole', 'Nellore', 'Tirupati',
        'Kurnool', 'Anantapur', 'Kadapa', 'Nandyal', 'Rajahmundry',
        'Kakinada', 'Eluru', 'Visakhapatnam', 'Machilipatnam', 'Tenali',
        'Bapatla', 'Chirala', 'Proddatur', 'Tadipatri', 'Dharmavaram',
        'Hindupur', 'Srikakulam', 'Vizianagaram', 'Amalapuram', 'Tanuku',
        'Narasaraopet', 'Gudivada', 'Jaggayyapet', 'Sattenapalle', 'Markapur',
    )

    def handle(self, *args, **options):
        created = 0
        demoted = 0
        with transaction.atomic():
            legacy_routes = Route.objects.filter(unique_identifier__startswith='AP-HYD-')
            for route in legacy_routes:
                if 'Nominatim seed' not in route.provenance and route.verification_status not in (
                    'VERIFIED',
                    'ROUTE_GEOMETRY_AVAILABLE',
                    'GPS_INCOMPLETE',
                ):
                    continue
                route.approval_status = Route.ApprovalStatus.DRAFT
                route.verification_status = 'UNVERIFIED'
                route.name = f'{route.origin} to {route.destination} (candidate)'
                route.provenance = (
                    'Candidate from the development plan; route service, stops, '
                    'distance, and geometry require authoritative verification.'
                )
                route.provenance_name = ''
                route.verification_notes = ''
                route.distance_km = None
                route.estimated_duration_minutes = None
                route.geometry = {}
                route.verified_by = None
                route.verified_at = None
                route.geometry_provenance = ''
                route.geometry_source_name = ''
                route.geometry_verified_by = None
                route.geometry_verified_at = None
                route.is_active = True
                route.save()
                seeded_geo_stop_ids = list(
                    route.stops.exclude(geography_stop_id=None)
                    .values_list('geography_stop_id', flat=True)
                )
                route.stops.update(
                    is_active=False,
                    is_verified=False,
                    verified_by=None,
                    verified_at=None,
                    gps_status='UNKNOWN',
                    gps_provenance='',
                    gps_source_name='',
                    verification_status='UNVERIFIED',
                    provenance='',
                    provenance_name='',
                    verification_notes='',
                )
                BusStop.objects.filter(
                    pk__in=seeded_geo_stop_ids,
                    verified_by__isnull=True,
                    provenance='https://www.openstreetmap.org/',
                ).update(
                    is_verified=False,
                    verified_at=None,
                    latitude=None,
                    longitude=None,
                    gps_provenance='',
                    gps_source_name='',
                    provenance='',
                    provenance_name='',
                    verification_notes='',
                    is_pickup=False,
                    is_approved_pickup=False,
                )
                seeded_city_ids = BusStop.objects.filter(
                    pk__in=seeded_geo_stop_ids,
                ).values_list('city_id', flat=True)
                City.objects.filter(
                    pk__in=seeded_city_ids,
                    verified_by__isnull=True,
                    provenance='https://www.openstreetmap.org/',
                ).update(
                    is_verified=False,
                    verified_at=None,
                    latitude=None,
                    longitude=None,
                    gps_provenance='',
                    gps_source_name='',
                    provenance='',
                    provenance_name='',
                    verification_notes='',
                )
                demoted += 1

            for index, origin in enumerate(self.CANDIDATES, start=1):
                identifier = f'AP-HYD-{index:02d}-{origin.upper()}'
                _, was_created = Route.objects.get_or_create(
                    unique_identifier=identifier,
                    defaults={
                        'name': f'{origin} to Hyderabad (candidate)',
                        'origin': origin,
                        'destination': 'Hyderabad',
                        'distance_km': None,
                        'estimated_duration_minutes': None,
                        'approval_status': Route.ApprovalStatus.DRAFT,
                        'verification_status': 'UNVERIFIED',
                        'provenance': (
                            'Candidate from the development plan; authoritative '
                            'route and stop sources are required.'
                        ),
                        'geometry': {},
                        'is_active': True,
                    },
                )
                created += int(was_created)

        self.stdout.write(self.style.SUCCESS(
            f'Created {created} unverified candidates; demoted {demoted} legacy auto-approved routes. '
            'No route stops or GPS coordinates were fabricated.'
        ))
