from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geography.models import BusStop, City, District, Locality, State


class GeographyAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client_api = APIClient()
        self.verifier = User.objects.create_user(
            email='geo-verifier@example.com',
            password='GeoPass!2026',
        )
        self.state = State.objects.create(
            name='Andhra Pradesh',
            code='AP',
            is_verified=True,
            verified_by=self.verifier,
            provenance='https://example.test/state',
            provenance_name='Test state source',
            verification_notes='State identity checked.',
        )
        self.district = District.objects.create(
            state=self.state,
            name='Krishna',
            is_verified=True,
            verified_by=self.verifier,
            provenance='https://example.test/district',
            provenance_name='Test district source',
            verification_notes='District membership checked.',
        )
        self.city = City.objects.create(
            district=self.district,
            name='Vijayawada',
            kind=City.LocationKind.CITY,
            latitude='16.506174',
            longitude='80.648015',
            is_verified=True,
            verified_by=self.verifier,
            provenance='https://example.test/city',
            provenance_name='Test city source',
            verification_notes='City identity checked.',
            gps_provenance='https://example.test/city-gps',
            gps_source_name='Test GPS source',
        )
        self.stop = BusStop.objects.create(
            city=self.city,
            name='Vijayawada Bus Station',
            latitude='16.506174',
            longitude='80.648015',
            is_pickup=True,
            is_approved_pickup=True,
            is_verified=True,
            verified_by=self.verifier,
            provenance='https://example.test/stop',
            provenance_name='Test stop source',
            verification_notes='Stop identity checked.',
            gps_provenance='https://example.test/stop-gps',
            gps_source_name='Test GPS source',
        )

    def test_partial_case_insensitive_geography_search(self):
        response = self.client_api.get('/api/v1/geography/search/?q=VIJA')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['data']['stops'])
        self.assertTrue(response.data['data']['cities'])

    def test_pickup_points_only_return_approved_verified_stops(self):
        response = self.client_api.get('/api/v1/geography/pickup-points/')
        self.assertEqual(response.status_code, 200)
        ids = [item['id'] for item in response.data['data']['pickup_points']]
        self.assertIn(self.stop.id, ids)

    def test_geography_admin_api_requires_admin_role(self):
        response = self.client_api.get('/api/v1/geography/admin/')
        self.assertEqual(response.status_code, 401)
        passenger = User.objects.create_user(
            email='geo-passenger@example.com',
            password='GeoPass!2026',
        )
        self.client_api.force_authenticate(user=passenger)
        response = self.client_api.get('/api/v1/geography/admin/')
        self.assertEqual(response.status_code, 403)

    def test_duplicate_stop_prevented_by_database_constraint(self):
        with self.assertRaises(Exception):
            BusStop.objects.create(
                city=self.city,
                name='Vijayawada Bus Station',
                is_pickup=True,
            )

    def test_public_search_excludes_unverified_locations(self):
        City.objects.create(
            district=self.district,
            name='Vijayawada Candidate',
            is_verified=False,
        )
        response = self.client_api.get('/api/v1/geography/search/?q=Candidate')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data']['cities'], [])

    def test_admin_verification_requires_gps_source_for_coordinates(self):
        admin = User.objects.create_user(
            email='geo-admin@example.com',
            password='GeoPass!2026',
            role=User.Role.ADMIN,
        )
        self.client_api.force_authenticate(user=admin)
        url = f'/api/v1/geography/admin/stops/{self.stop.id}/verify/'
        response = self.client_api.post(url, {
            'provenance': 'https://example.test/stop',
            'provenance_name': 'Test stop source',
            'verification_notes': 'Checked against test records.',
            'is_pickup': True,
            'approve_pickup': True,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        response = self.client_api.post(url, {
            'provenance': 'https://example.test/stop',
            'provenance_name': 'Test stop source',
            'verification_notes': 'Checked against test records.',
            'gps_provenance': 'https://example.test/stop-gps',
            'gps_source_name': 'Test GPS source',
            'is_pickup': True,
            'approve_pickup': True,
        }, format='json')
        self.assertEqual(response.status_code, 200)

    def test_admin_cannot_create_city_with_out_of_range_coordinates(self):
        admin = User.objects.create_user(
            email='geo-coordinate-admin@example.com',
            password='GeoPass!2026',
            role=User.Role.ADMIN,
        )
        self.client_api.force_authenticate(user=admin)
        response = self.client_api.post('/api/v1/geography/admin/cities/', {
            'district': self.district.id,
            'name': 'Out of range',
            'kind': 'CITY',
            'latitude': 91,
            'longitude': 80,
        }, format='json')
        self.assertEqual(response.status_code, 400)

    def test_bus_stop_rejects_locality_from_another_city(self):
        other_city = City.objects.create(
            district=self.district,
            name='Other City',
            kind=City.LocationKind.CITY,
        )
        locality = Locality.objects.create(
            city=self.city,
            name='Test Locality',
            kind=Locality.LocalityKind.AREA,
        )
        admin = User.objects.create_user(
            email='geo-relation-admin@example.com',
            password='GeoPass!2026',
            role=User.Role.ADMIN,
        )
        self.client_api.force_authenticate(user=admin)
        response = self.client_api.post('/api/v1/geography/admin/stops/', {
            'city': other_city.id,
            'locality': locality.id,
            'name': 'Mismatched Stop',
        }, format='json')
        self.assertEqual(response.status_code, 400)
