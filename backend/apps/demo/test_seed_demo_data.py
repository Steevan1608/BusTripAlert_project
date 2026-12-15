from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geography.models import BusStop, City, District, Locality, State
from apps.demo.management.commands.seed_demo_data import DEMO_MARKER
from apps.routes.models import Route, RouteStop


class DemoSeedDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo_data', verbosity=0)
        cls.admin = User.objects.create_user(
            email='demo-seed-admin@example.com',
            password='DemoSeedPass!2026',
            name='Demo Seed Admin',
            role=User.Role.ADMIN,
        )

    def _demo_counts(self):
        return {
            'states': State.objects.filter(provenance=DEMO_MARKER).count(),
            'districts': District.objects.filter(provenance=DEMO_MARKER).count(),
            'cities': City.objects.filter(provenance=DEMO_MARKER).count(),
            'localities': Locality.objects.filter(provenance=DEMO_MARKER).count(),
            'bus_stops': BusStop.objects.filter(provenance=DEMO_MARKER).count(),
            'routes': Route.objects.filter(provenance=DEMO_MARKER).count(),
            'route_stops': RouteStop.objects.filter(provenance=DEMO_MARKER).count(),
        }

    def test_seed_command_succeeds_and_is_idempotent(self):
        before = self._demo_counts()
        output = StringIO()

        call_command('seed_demo_data', stdout=output, verbosity=0)
        call_command('seed_demo_data', verbosity=0)

        self.assertIn('DEVELOPMENT DATA READY', output.getvalue())
        self.assertEqual(self._demo_counts(), before)
        self.assertEqual(before, {
            'states': 2,
            'districts': 14,
            'cities': 16,
            'localities': 15,
            'bus_stops': 30,
            'routes': 30,
            'route_stops': 450,
        })

    def test_demo_records_are_marked_unverified_and_unapproved(self):
        for model in (State, District, City, Locality, BusStop):
            records = model.objects.filter(provenance=DEMO_MARKER)
            self.assertTrue(records.exists())
            self.assertFalse(records.filter(is_verified=True).exists())
            self.assertFalse(records.filter(verified_by__isnull=False).exists())
            self.assertTrue(records.filter(provenance_name='DEMO/DEVELOPMENT').exists())
            self.assertTrue(records.filter(verification_notes__contains='UNVERIFIED').exists())
            self.assertTrue(records.filter(verification_notes__contains='NOT APPROVED').exists())

        routes = Route.objects.filter(provenance=DEMO_MARKER)
        self.assertEqual(routes.filter(verification_status='UNVERIFIED').count(), 30)
        self.assertFalse(routes.exclude(approval_status=Route.ApprovalStatus.DRAFT).exists())
        self.assertFalse(routes.filter(verified_by__isnull=False).exists())
        self.assertFalse(routes.exclude(geometry={}).exists())

        route_stops = RouteStop.objects.filter(provenance=DEMO_MARKER)
        self.assertFalse(route_stops.filter(is_verified=True).exists())
        self.assertFalse(route_stops.exclude(verification_status='UNVERIFIED').exists())
        self.assertFalse(BusStop.objects.filter(
            provenance=DEMO_MARKER,
            is_approved_pickup=True,
        ).exists())

    def test_routes_have_15_distinct_ordered_stops_and_valid_endpoints(self):
        routes = Route.objects.filter(provenance=DEMO_MARKER)
        for route in routes:
            stops = list(route.ordered_stops)
            with self.subTest(route=route.unique_identifier):
                self.assertEqual(len(stops), 15)
                self.assertEqual([stop.sequence for stop in stops], list(range(1, 16)))
                geography_stop_ids = [stop.geography_stop_id for stop in stops]
                self.assertEqual(len(set(geography_stop_ids)), 15)
                self.assertEqual(stops[0].geography_stop.city.name, route.origin)
                self.assertEqual(stops[-1].geography_stop.city.name, route.destination)
                self.assertTrue(all(stop.latitude is not None for stop in stops))
                self.assertTrue(all(stop.longitude is not None for stop in stops))
                self.assertTrue(all(stop.gps_status == 'UNKNOWN' for stop in stops))
                self.assertFalse(route.eligibility()['eligible'])
                self.assertEqual(route.eligibility()['stop_count'], 15)

        duplicate_sequences = (
            RouteStop.objects.filter(provenance=DEMO_MARKER)
            .values('route_id', 'sequence')
            .distinct()
            .count()
        )
        duplicate_places = (
            RouteStop.objects.filter(provenance=DEMO_MARKER)
            .values('route_id', 'geography_stop_id')
            .distinct()
            .count()
        )
        self.assertEqual(duplicate_sequences, 450)
        self.assertEqual(duplicate_places, 450)

    def test_fewer_than_15_stops_is_ineligible_and_duplicates_are_rejected(self):
        route = Route.objects.get(unique_identifier='DEMO-HYDERABAD-TO-VIJAYAWADA')
        route.ordered_stops.last().delete()
        eligibility = route.eligibility()
        self.assertFalse(eligibility['eligible'])
        self.assertEqual(eligibility['stop_count'], 14)
        self.assertIn('At least 15 ordered stops are required.', eligibility['reasons'])

        first_stop = route.ordered_stops.first()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RouteStop.objects.create(
                    route=route,
                    geography_stop=first_stop.geography_stop,
                    name=first_stop.name,
                    sequence=16,
                )

    def test_demo_gps_coordinates_are_paired_in_range_and_not_verified(self):
        stop = BusStop.objects.filter(provenance=DEMO_MARKER).first()
        stop.full_clean()
        self.assertIsNotNone(stop.latitude)
        self.assertIsNotNone(stop.longitude)
        self.assertEqual(stop.gps_provenance, DEMO_MARKER)
        self.assertFalse(stop.is_verified)

        incomplete = BusStop(
            city=stop.city,
            name='DEMO invalid unpaired coordinate',
            latitude=stop.latitude,
        )
        with self.assertRaises(ValidationError):
            incomplete.full_clean()

        out_of_range = BusStop(
            city=stop.city,
            name='DEMO invalid out-of-range coordinate',
            latitude='91.000000',
            longitude='78.000000',
        )
        with self.assertRaises(ValidationError):
            out_of_range.full_clean()

    def test_geography_apis_do_not_publish_unverified_demo_records(self):
        client = APIClient()
        endpoints = (
            ('/api/v1/geography/states/', 'states'),
            ('/api/v1/geography/districts/', 'districts'),
            ('/api/v1/geography/cities/', 'cities'),
            ('/api/v1/geography/locations/', 'locations'),
            ('/api/v1/geography/stops/?search=DEMO&city=Hyderabad', 'stops'),
        )
        for url, collection in endpoints:
            with self.subTest(url=url):
                response = client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data['data'][collection], [])

        search = client.get('/api/v1/geography/search/?q=hyd')
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.data['data']['cities'], [])
        self.assertEqual(search.data['data']['locations'], [])
        self.assertEqual(search.data['data']['stops'], [])

        pickup_points = client.get('/api/v1/geography/pickup-points/')
        self.assertEqual(pickup_points.status_code, 200)
        self.assertEqual(pickup_points.data['data']['pickup_points'], [])

    def test_route_apis_exercise_demo_search_stops_map_and_eligibility(self):
        public_client = APIClient()
        self.assertEqual(
            public_client.get('/api/v1/routes/search/?q=hyd').data['data']['routes'],
            [],
        )
        self.assertEqual(public_client.get('/api/v1/routes/').data['data']['routes'], [])

        route = Route.objects.get(unique_identifier='DEMO-HYDERABAD-TO-VIJAYAWADA')
        admin_client = APIClient()
        admin_client.force_authenticate(user=self.admin)
        search = admin_client.get('/api/v1/routes/search/?q=hyd')
        self.assertEqual(search.status_code, 200)
        self.assertEqual(len(search.data['data']['routes']), 30)

        route_stops = admin_client.get(f'/api/v1/routes/{route.pk}/stops/')
        self.assertEqual(route_stops.status_code, 200)
        self.assertEqual(len(route_stops.data['data']['stops']), 15)

        eligibility = admin_client.get(f'/api/v1/routes/{route.pk}/eligibility/')
        self.assertEqual(eligibility.status_code, 200)
        self.assertFalse(eligibility.data['data']['eligibility']['eligible'])
        self.assertEqual(eligibility.data['data']['eligibility']['verified_stop_count'], 0)

        map_response = public_client.get(f'/api/v1/routes/{route.pk}/map/')
        self.assertEqual(map_response.status_code, 404)

        approval = admin_client.post(f'/api/v1/routes/{route.pk}/approve/')
        self.assertEqual(approval.status_code, 400)
        route.refresh_from_db()
        self.assertEqual(route.approval_status, Route.ApprovalStatus.DRAFT)
        self.assertEqual(route.verification_status, 'UNVERIFIED')
        self.assertIsNone(route.verified_by_id)
