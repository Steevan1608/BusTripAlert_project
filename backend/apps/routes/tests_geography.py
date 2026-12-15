from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geography.models import BusStop, City, District, State
from apps.routes.models import Route, RouteStop


class RouteMasterAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client_api = APIClient()
        self.admin = User.objects.create_user(
            email='route-admin@example.com',
            password='RoutePass!2026',
            role=User.Role.ADMIN,
        )
        self.state = State.objects.create(
            name='Andhra Pradesh',
            code='AP',
            is_verified=True,
            verified_by=self.admin,
            provenance='https://example.test/state',
            provenance_name='Test state source',
            verification_notes='State source reviewed.',
        )
        self.district = District.objects.create(
            state=self.state,
            name='Test District',
            is_verified=True,
            verified_by=self.admin,
            provenance='https://example.test/district',
            provenance_name='Test district source',
            verification_notes='District source reviewed.',
        )

    def create_eligible_route(self, coordinate_first=False, **route_overrides):
        route = Route.objects.create(
            name='Hyderabad Vijayawada',
            origin='Vijayawada',
            destination='Hyderabad',
            distance_km='272',
            estimated_duration_minutes=360,
            approval_status=Route.ApprovalStatus.APPROVED,
            verification_status='VERIFIED',
            verified_by=self.admin,
            verified_at=timezone.now(),
            provenance='https://example.test/route',
            provenance_name='Test route source',
            verification_notes='Route facts checked against test data.',
            **route_overrides,
        )
        for sequence in range(1, 16):
            city_name = 'Vijayawada' if sequence == 1 else 'Hyderabad' if sequence == 15 else f'Route City {sequence}'
            city = City.objects.create(
                district=self.district,
                name=city_name,
                kind=City.LocationKind.CITY,
                is_verified=True,
                verified_by=self.admin,
                provenance='https://example.test/city',
                provenance_name='Test city source',
                verification_notes='City source reviewed.',
            )
            geography_stop = BusStop.objects.create(
                city=city,
                name=f'{city_name} Stop',
                is_verified=True,
                verified_by=self.admin,
                provenance='https://example.test/geography-stop',
                provenance_name='Test stop source',
                verification_notes='Stop identity confirmed.',
                latitude='16.500000' if coordinate_first and sequence == 1 else None,
                longitude='80.600000' if coordinate_first and sequence == 1 else None,
                gps_provenance='https://example.test/gps' if coordinate_first and sequence == 1 else '',
                gps_source_name='Test GPS source' if coordinate_first and sequence == 1 else '',
            )
            RouteStop.objects.create(
                route=route,
                geography_stop=geography_stop,
                name=geography_stop.name,
                sequence=sequence,
                is_verified=True,
                verified_by=self.admin,
                verified_at=timezone.now(),
                verification_status='VERIFIED',
                provenance='https://example.test/route-stop',
                provenance_name='Test route source',
                verification_notes='Route stop confirmed.',
                latitude=geography_stop.latitude,
                longitude=geography_stop.longitude,
            )
        return route

    def test_route_search_requires_two_character_query(self):
        response = self.client_api.get('/api/v1/routes/search/?q=a')
        self.assertEqual(response.status_code, 400)

    def test_admin_creates_route_as_draft_without_auto_approval(self):
        self.client_api.force_authenticate(user=self.admin)
        response = self.client_api.post('/api/v1/routes/', {
            'name': 'New candidate route',
            'origin': 'Vijayawada',
            'destination': 'Hyderabad',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        route = Route.objects.get(pk=response.data['data']['route']['id'])
        self.assertEqual(route.approval_status, Route.ApprovalStatus.DRAFT)
        self.assertEqual(route.verification_status, 'UNVERIFIED')
        self.assertTrue(route.unique_identifier)

    def test_route_search_is_partial_and_case_insensitive(self):
        route = self.create_eligible_route()
        response = self.client_api.get('/api/v1/routes/search/?q=vij')
        self.assertEqual(response.status_code, 200)
        ids = [item['id'] for item in response.data['data']['routes']]
        self.assertIn(route.id, ids)

    def test_approval_rejects_route_without_verified_stops(self):
        route = Route.objects.create(
            name='Candidate Route',
            origin='Vijayawada',
            destination='Hyderabad',
        )
        self.client_api.force_authenticate(user=self.admin)
        response = self.client_api.post(f'/api/v1/routes/{route.id}/approve/')
        self.assertEqual(response.status_code, 400)

    def test_verified_route_can_be_approved(self):
        route = self.create_eligible_route()
        route.approval_status = Route.ApprovalStatus.DRAFT
        route.save(update_fields=['approval_status'])
        self.client_api.force_authenticate(user=self.admin)
        response = self.client_api.post(f'/api/v1/routes/{route.id}/approve/')
        self.assertEqual(response.status_code, 200)
        route.refresh_from_db()
        self.assertEqual(route.approval_status, Route.ApprovalStatus.APPROVED)

    def test_route_with_coordinates_requires_named_gps_verification(self):
        route = self.create_eligible_route(coordinate_first=True)
        eligibility = route.eligibility()
        self.assertFalse(eligibility['eligible'])
        self.assertIn(
            'Every supplied stop coordinate requires GPS verification and provenance.',
            eligibility['reasons'],
        )
        first_stop = route.ordered_stops.first()
        first_stop.gps_status = 'VERIFIED'
        first_stop.gps_provenance = 'https://example.test/gps'
        first_stop.gps_source_name = 'Test GPS source'
        first_stop.save(update_fields=['gps_status', 'gps_provenance', 'gps_source_name'])
        self.assertTrue(route.eligibility()['eligible'])

    def test_route_stop_duplicate_is_rejected(self):
        route = self.create_eligible_route()
        first_stop = route.ordered_stops.first()
        self.client_api.force_authenticate(user=self.admin)
        response = self.client_api.post(
            f'/api/v1/routes/{route.id}/stops/',
            {'geography_stop': first_stop.geography_stop_id, 'sequence': 16},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_route_verification_persists_named_source_and_notes(self):
        route = Route.objects.create(
            name='Candidate Route',
            origin='Vijayawada',
            destination='Hyderabad',
        )
        self.client_api.force_authenticate(user=self.admin)
        response = self.client_api.post(
            f'/api/v1/routes/{route.id}/verify/',
            {
                'provenance': 'https://example.test/route',
                'provenance_name': 'Official timetable',
                'verification_notes': 'Service and endpoint records cross-checked.',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        route.refresh_from_db()
        self.assertEqual(route.provenance_name, 'Official timetable')
        self.assertEqual(route.verification_notes, 'Service and endpoint records cross-checked.')

    def test_route_stop_requires_verified_geography_master_record(self):
        route = Route.objects.create(
            name='Candidate Route',
            origin='Vijayawada',
            destination='Hyderabad',
        )
        city = City.objects.create(
            district=self.district,
            name='Unverified Stop City',
        )
        geography_stop = BusStop.objects.create(
            city=city,
            name='Unverified Master Stop',
        )
        self.client_api.force_authenticate(user=self.admin)
        response = self.client_api.post(
            f'/api/v1/routes/{route.id}/stops/',
            {'geography_stop': geography_stop.id, 'sequence': 1},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_route_verification_rejects_malformed_geojson_coordinates(self):
        route = Route.objects.create(
            name='Candidate Route',
            origin='Vijayawada',
            destination='Hyderabad',
        )
        self.client_api.force_authenticate(user=self.admin)
        response = self.client_api.post(
            f'/api/v1/routes/{route.id}/verify/',
            {
                'provenance': 'https://example.test/route',
                'provenance_name': 'Test route source',
                'verification_notes': 'Candidate route source reviewed.',
                'geometry_provenance': 'https://example.test/geometry',
                'geometry_source_name': 'Test geometry source',
                'geometry': {
                    'type': 'LineString',
                    'coordinates': [['not-a-number', 16.5], [78.4, 17.4]],
                },
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_eligibility_requires_destination_as_final_ordered_stop(self):
        route = self.create_eligible_route()
        route.destination = 'Not the final city'
        route.save(update_fields=['destination'])
        self.assertFalse(route.eligibility()['eligible'])
        self.assertIn(
            'The last stop must match the route destination.',
            route.eligibility()['reasons'],
        )

    def test_route_requires_15_stops_and_13_intermediate_stops(self):
        route = self.create_eligible_route()
        route.ordered_stops.last().delete()
        eligibility = route.eligibility()
        self.assertFalse(eligibility['eligible'])
        self.assertIn('At least 15 ordered stops are required.', eligibility['reasons'])
        self.assertIn('At least 13 intermediate stops are required.', eligibility['reasons'])

    def test_route_submit_and_admin_reject_workflows(self):
        route = self.create_eligible_route()
        route.approval_status = Route.ApprovalStatus.DRAFT
        route.save(update_fields=['approval_status'])
        operator_user = User.objects.create_user(
            email='stage4-submit@example.com',
            password='SubmitPass!2026',
            role=User.Role.OPERATOR,
        )
        from apps.operators.models import OperatorProfile
        profile = OperatorProfile.objects.create(
            user=operator_user,
            company_name='Stage Four Operator',
            license_number='STAGE4-001',
            approval_status=OperatorProfile.ApprovalStatus.APPROVED,
        )
        route.operator = profile
        route.save(update_fields=['operator'])

        passenger = APIClient()
        passenger.force_authenticate(user=User.objects.create_user(
            email='stage4-passenger@example.com',
            password='PassengerStrong!2026',
        ))
        unauthorized = passenger.post(f'/api/v1/routes/{route.id}/reject/', {
            'rejection_reason': 'Not authorized.',
        })
        self.assertEqual(unauthorized.status_code, 403)

        operator = APIClient()
        operator.force_authenticate(user=operator_user)
        submitted = operator.post(f'/api/v1/routes/{route.id}/submit/')
        self.assertEqual(submitted.status_code, 200)
        route.refresh_from_db()
        self.assertEqual(route.approval_status, Route.ApprovalStatus.PENDING)

        admin = APIClient()
        admin.force_authenticate(user=self.admin)
        rejected = admin.post(f'/api/v1/routes/{route.id}/reject/', {
            'rejection_reason': 'Insufficient operating evidence.',
        })
        self.assertEqual(rejected.status_code, 200)
        route.refresh_from_db()
        self.assertEqual(route.approval_status, Route.ApprovalStatus.REJECTED)
        self.assertEqual(route.rejection_reason, 'Insufficient operating evidence.')
        self.assertEqual(route.rejected_by_id, self.admin.id)

    def test_candidate_seed_is_repeatable_and_creates_no_stops(self):
        call_command('seed_route_candidates', verbosity=0)
        first_count = Route.objects.filter(unique_identifier__startswith='AP-HYD-').count()
        call_command('seed_route_candidates', verbosity=0)
        self.assertEqual(
            Route.objects.filter(unique_identifier__startswith='AP-HYD-').count(),
            first_count,
        )
        self.assertEqual(first_count, 30)
        self.assertEqual(
            RouteStop.objects.filter(
                route__unique_identifier__startswith='AP-HYD-',
                is_active=True,
            ).count(),
            0,
        )

    def test_candidate_seed_demotes_legacy_generated_coordinates(self):
        city = City.objects.create(
            district=self.district,
            name='Legacy City',
            latitude='16.000000',
            longitude='80.000000',
            is_verified=True,
            provenance='https://www.openstreetmap.org/',
        )
        geography_stop = BusStop.objects.create(
            city=city,
            name='Legacy Bus Stand',
            latitude='16.000000',
            longitude='80.000000',
            is_verified=True,
            provenance='https://www.openstreetmap.org/',
        )
        route = Route.objects.create(
            unique_identifier='AP-HYD-01-VIJAYAWADA',
            name='Legacy seeded route',
            origin='Vijayawada',
            destination='Hyderabad',
            approval_status=Route.ApprovalStatus.APPROVED,
            verification_status='VERIFIED',
            provenance='OpenStreetMap Nominatim seed; manual route verification required',
        )
        RouteStop.objects.create(
            route=route,
            geography_stop=geography_stop,
            name=geography_stop.name,
            sequence=1,
        )
        call_command('seed_route_candidates', verbosity=0)
        route.refresh_from_db()
        geography_stop.refresh_from_db()
        city.refresh_from_db()
        route_stop = route.stops.get()
        self.assertEqual(route.approval_status, Route.ApprovalStatus.DRAFT)
        self.assertFalse(route_stop.is_active)
        self.assertIsNone(geography_stop.latitude)
        self.assertFalse(geography_stop.is_verified)
        self.assertIsNone(city.latitude)
        self.assertFalse(city.is_verified)
        RouteStop.objects.create(
            route=route,
            name='Replacement master stop',
            sequence=1,
        )
