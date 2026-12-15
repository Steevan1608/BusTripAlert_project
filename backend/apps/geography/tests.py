import csv
import io
import tempfile
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geography.models import BusStop, City, Country, District, Locality, State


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
        self.locality = Locality.objects.create(
            city=self.city,
            name='Central Area',
            kind=Locality.LocalityKind.AREA,
            is_verified=True,
            verified_by=self.verifier,
            provenance='https://example.test/locality',
            provenance_name='Test locality source',
            verification_notes='Locality identity checked.',
        )
        self.stop = BusStop.objects.create(
            city=self.city,
            locality=self.locality,
            name='Vijayawada Bus Station',
            code='VJA-01',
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
        response = self.client_api.get('/api/v1/geography/search/?q=viJ')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['data']['stops'])
        self.assertTrue(response.data['data']['cities'])
        short_query = self.client_api.get('/api/v1/geography/search/?q=v')
        self.assertEqual(short_query.status_code, 400)

    def test_public_hierarchy_endpoints_filter_and_return_related_records(self):
        requests = (
            ('/api/v1/geography/states/?search=andH', 'states', 'name', 'Andhra Pradesh'),
            ('/api/v1/geography/districts/?search=KRI', 'districts', 'name', 'Krishna'),
            ('/api/v1/geography/cities/?search=VIJ', 'cities', 'name', 'Vijayawada'),
            ('/api/v1/geography/locations/?search=central', 'locations', 'name', 'Central Area'),
            ('/api/v1/geography/stops/?search=station&city=VIJA', 'stops', 'name', 'Vijayawada Bus Station'),
        )
        for url, collection, name_field, expected_name in requests:
            with self.subTest(url=url):
                response = self.client_api.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data['data'][collection][0][name_field], expected_name)

        city_record = self.client_api.get('/api/v1/geography/cities/?search=vij').data['data']['cities'][0]
        locality_record = self.client_api.get(
            '/api/v1/geography/locations/?search=central'
        ).data['data']['locations'][0]
        stop_response = self.client_api.get(f'/api/v1/geography/stops/{self.stop.id}/')
        stop_record = stop_response.data['data']['stop']
        self.assertEqual(city_record['district'], self.district.id)
        self.assertEqual(city_record['state_name'], self.state.name)
        self.assertEqual(locality_record['city'], self.city.id)
        self.assertEqual(stop_record['city'], self.city.id)
        self.assertEqual(stop_record['locality'], self.locality.id)
        self.assertTrue(stop_record['is_verified'])

    def test_country_town_village_and_rejection_workflows(self):
        admin = User.objects.create_user(
            email='geo-stage3-admin@example.com',
            password='GeoPass!2026',
            role=User.Role.ADMIN,
        )
        country = Country.objects.create(
            name='India',
            code='IN',
            is_verified=True,
            verified_by=admin,
            provenance='https://example.test/country',
            provenance_name='Test country source',
            verification_notes='Country source reviewed.',
        )
        town = City.objects.create(
            district=self.district,
            name='Stage Three Town',
            kind=City.LocationKind.TOWN,
            is_verified=True,
            verified_by=admin,
            provenance='https://example.test/town',
            provenance_name='Test town source',
            verification_notes='Town source reviewed.',
        )
        village = City.objects.create(
            district=self.district,
            name='Stage Three Village',
            kind=City.LocationKind.VILLAGE,
            is_verified=True,
            verified_by=admin,
            provenance='https://example.test/village',
            provenance_name='Test village source',
            verification_notes='Village source reviewed.',
        )

        public = APIClient()
        countries = public.get('/api/v1/geography/countries/')
        towns = public.get('/api/v1/geography/towns/')
        villages = public.get('/api/v1/geography/villages/')
        self.assertEqual(countries.status_code, 200)
        self.assertIn(country.code, [item['code'] for item in countries.data['data']['countries']])
        self.assertIn(town.name, [item['name'] for item in towns.data['data']['towns']])
        self.assertIn(village.name, [item['name'] for item in villages.data['data']['villages']])

        admin_client = APIClient()
        admin_client.force_authenticate(user=admin)
        rejected = admin_client.post(
            f'/api/v1/geography/admin/cities/{town.id}/reject/',
            {'rejection_reason': 'Source evidence was insufficient.'},
            format='json',
        )
        self.assertEqual(rejected.status_code, 200)
        town.refresh_from_db()
        self.assertFalse(town.is_active)
        self.assertFalse(town.is_verified)
        self.assertEqual(town.rejection_reason, 'Source evidence was insufficient.')

    def test_geography_demo_seed_is_repeat_safe_and_separate_from_verified_lists(self):
        call_command('seed_geography_demo', verbosity=0)
        call_command('seed_geography_demo', verbosity=0)

        response = self.client_api.get('/api/v1/geography/demo/')
        self.assertEqual(response.status_code, 200)
        demo = response.data['data']
        self.assertTrue(demo['is_demo_data'])
        self.assertEqual(len(demo['states']), 15)
        self.assertEqual(len(demo['districts']), 15)
        self.assertEqual(len(demo['cities']), 15)
        self.assertEqual(len(demo['localities']), 15)
        self.assertEqual(len(demo['stops']), 15)
        self.assertTrue(all(not item['is_verified'] for item in demo['stops']))
        self.assertTrue(all(item['latitude'] is None for item in demo['stops']))
        self.assertTrue(all(not item['is_approved_pickup'] for item in demo['stops']))

        public_stops = self.client_api.get('/api/v1/geography/stops/')
        public_stop_ids = [item['id'] for item in public_stops.data['data']['stops']]
        self.assertTrue(all(item['id'] not in public_stop_ids for item in demo['stops']))

    def test_csv_import_exposes_requested_stops_as_unverified_demo_candidates(self):
        call_command('import_geography_csv_demo', verbosity=0)
        call_command('import_geography_csv_demo', verbosity=0)

        response = self.client_api.get('/api/v1/geography/demo/')
        self.assertEqual(response.status_code, 200)
        csv_stops = response.data['data']['csv_stops']
        requested = {stop['name']: stop for stop in csv_stops}
        pickup = requested['Pandit Nehru Bus Station']
        destination = requested['MGBS Hyderabad']
        for stop in (pickup, destination):
            self.assertEqual(stop['source_type'], 'DEMO_DATA')
            self.assertEqual(stop['verification_status'], 'UNVERIFIED')
            self.assertFalse(stop['is_verified'])
            self.assertFalse(stop['is_approved_pickup'])
            self.assertIsNone(stop['latitude'])
            self.assertIsNone(stop['longitude'])

        public_stops = self.client_api.get('/api/v1/geography/stops/')
        public_ids = {stop['id'] for stop in public_stops.data['data']['stops']}
        self.assertNotIn(pickup['id'], public_ids)
        self.assertNotIn(destination['id'], public_ids)

    def test_csv_reimport_preserves_administrator_verification_and_pickup_decisions(self):
        call_command('import_geography_csv_demo', verbosity=0)
        stop = BusStop.objects.get(code='AP-VJA-001')
        stop.is_verified = True
        stop.is_approved_pickup = True
        stop.verified_by = self.verifier
        stop.provenance = 'https://example.test/verified-stop'
        stop.provenance_name = 'Administrator-reviewed source'
        stop.verification_notes = 'Verified in the admin workflow.'
        stop.save()

        call_command('import_geography_csv_demo', verbosity=0)
        stop.refresh_from_db()
        self.assertTrue(stop.is_verified)
        self.assertTrue(stop.is_approved_pickup)
        self.assertEqual(stop.verified_by, self.verifier)
        self.assertEqual(stop.provenance, 'https://example.test/verified-stop')
        self.assertEqual(stop.provenance_name, 'Administrator-reviewed source')

    def test_pickup_points_only_return_approved_verified_stops(self):
        response = self.client_api.get('/api/v1/geography/pickup-points/')
        self.assertEqual(response.status_code, 200)
        ids = [item['id'] for item in response.data['data']['pickup_points']]
        self.assertIn(self.stop.id, ids)

        filtered = self.client_api.get('/api/v1/geography/pickup-points/?search=vja')
        filtered_ids = [item['id'] for item in filtered.data['data']['pickup_points']]
        self.assertEqual(filtered_ids, [self.stop.id])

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
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                BusStop.objects.create(
                    city=self.city,
                    name='vijayawada bus station',
                    is_pickup=True,
                )

    def test_case_insensitive_database_constraints_prevent_duplicates(self):
        duplicate_creators = (
            lambda: State.objects.create(name='andhra pradesh', code='OTHER'),
            lambda: State.objects.create(name='Different State', code='ap'),
            lambda: District.objects.create(state=self.state, name='krishna'),
            lambda: City.objects.create(
                district=self.district,
                name='vijayawada',
                kind=City.LocationKind.CITY,
            ),
            lambda: Locality.objects.create(
                city=self.city,
                name='central area',
                kind=Locality.LocalityKind.AREA,
            ),
            lambda: BusStop.objects.create(
                city=self.city,
                name='Different Stop',
                code='vja-01',
            ),
        )
        for create_duplicate in duplicate_creators:
            with self.subTest(create_duplicate=create_duplicate):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        create_duplicate()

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
        unpaired_response = self.client_api.post('/api/v1/geography/admin/cities/', {
            'district': self.district.id,
            'name': 'Unpaired coordinate',
            'kind': 'CITY',
            'latitude': 16.5,
        }, format='json')
        self.assertEqual(unpaired_response.status_code, 400)

    def test_geography_admin_create_rejects_duplicate_names_and_client_verification(self):
        admin = User.objects.create_user(
            email='geo-duplicate-admin@example.com',
            password='GeoPass!2026',
            role=User.Role.ADMIN,
        )
        self.client_api.force_authenticate(user=admin)
        response = self.client_api.post('/api/v1/geography/admin/cities/', {
            'district': self.district.id,
            'name': ' vijayawada ',
            'kind': 'CITY',
            'is_verified': True,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(City.objects.filter(name=' vijayawada ').exists())

    def test_create_accepts_valid_gps_but_never_accepts_client_verification(self):
        admin = User.objects.create_user(
            email='geo-create-admin@example.com',
            password='GeoPass!2026',
            role=User.Role.ADMIN,
        )
        self.client_api.force_authenticate(user=admin)
        response = self.client_api.post('/api/v1/geography/admin/cities/', {
            'district': self.district.id,
            'name': 'Candidate with GPS',
            'kind': 'CITY',
            'latitude': -90,
            'longitude': 180,
            'is_verified': True,
        }, format='json')

        self.assertEqual(response.status_code, 201)
        city = City.objects.get(name='Candidate with GPS')
        self.assertEqual((city.latitude, city.longitude), (-90, 180))
        self.assertFalse(city.is_verified)
        self.assertIsNone(city.verified_by)

    def test_verification_requires_authorized_admin_and_verified_parents(self):
        admin = User.objects.create_user(
            email='geo-workflow-admin@example.com',
            password='GeoPass!2026',
            role=User.Role.ADMIN,
        )
        passenger = User.objects.create_user(
            email='geo-workflow-passenger@example.com',
            password='GeoPass!2026',
        )
        state = State.objects.create(name='Candidate State', code='CS')
        district = District.objects.create(state=state, name='Candidate District')
        city = City.objects.create(
            district=district,
            name='Candidate City',
            kind=City.LocationKind.CITY,
        )
        locality = Locality.objects.create(
            city=city,
            name='Candidate Locality',
            kind=Locality.LocalityKind.LOCALITY,
        )
        stop = BusStop.objects.create(
            city=city,
            locality=locality,
            name='Candidate Stop',
            is_pickup=True,
        )
        base_evidence = {
            'provenance': 'https://sources.example.test/geography',
            'provenance_name': 'Test-only evidence',
            'verification_notes': 'Test-only evidence used to exercise the verification workflow.',
        }
        verify_url = lambda kind, obj: f'/api/v1/geography/admin/{kind}/{obj.pk}/verify/'

        district_url = verify_url('districts', district)
        response = self.client_api.post(district_url, base_evidence, format='json')
        self.assertEqual(response.status_code, 401)

        self.client_api.force_authenticate(user=passenger)
        response = self.client_api.post(district_url, base_evidence, format='json')
        self.assertEqual(response.status_code, 403)

        self.client_api.force_authenticate(user=admin)
        response = self.client_api.post(district_url, base_evidence, format='json')
        self.assertEqual(response.status_code, 400)

        response = self.client_api.post(
            verify_url('states', state),
            base_evidence,
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        response = self.client_api.post(district_url, base_evidence, format='json')
        self.assertEqual(response.status_code, 200)

        gps_evidence = {
            **base_evidence,
            'gps_provenance': 'https://sources.example.test/gps',
            'gps_source_name': 'Test-only GPS evidence',
        }
        for kind, obj, evidence in (
            ('cities', city, gps_evidence),
            ('locations', locality, base_evidence),
            ('stops', stop, gps_evidence),
        ):
            payload = dict(evidence)
            if kind == 'stops':
                payload.update({'is_pickup': True, 'approve_pickup': True})
            response = self.client_api.post(
                verify_url(kind, obj),
                payload,
                format='json',
            )
            self.assertEqual(response.status_code, 200)

        stop.refresh_from_db()
        self.assertTrue(stop.is_verified)
        self.assertEqual(stop.verified_by, admin)
        self.assertTrue(stop.is_approved_pickup)
        pickup_response = self.client_api.get('/api/v1/geography/pickup-points/')
        ids = [item['id'] for item in pickup_response.data['data']['pickup_points']]
        self.assertIn(stop.id, ids)

    def test_unverified_and_unapproved_stops_are_not_pickup_points(self):
        candidate = BusStop.objects.create(
            city=self.city,
            name='Candidate Pickup',
            is_pickup=True,
            is_approved_pickup=False,
        )
        response = self.client_api.get('/api/v1/geography/pickup-points/')
        ids = [item['id'] for item in response.data['data']['pickup_points']]
        self.assertNotIn(candidate.id, ids)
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


class GeographyImportCommandTests(TestCase):
    columns = (
        'record_type', 'state_name', 'state_code', 'district_name', 'city_name',
        'city_kind', 'locality_name', 'locality_kind', 'stop_name', 'stop_code',
        'latitude', 'longitude', 'is_pickup', 'provenance', 'provenance_name',
        'verification_notes', 'gps_provenance', 'gps_source_name', 'verification_status',
    )

    def _row(self, record_type, **values):
        row = dict.fromkeys(self.columns, '')
        row.update({
            'record_type': record_type,
            'state_name': 'Import Test State',
            'state_code': 'ITS',
            'provenance': 'https://source.example.test/geography',
            'provenance_name': 'Test-only source',
            'verification_notes': 'Candidate record for importer tests.',
            'verification_status': 'UNVERIFIED',
        })
        if record_type in ('district', 'city', 'locality', 'stop'):
            row['district_name'] = 'Import Test District'
        if record_type in ('city', 'locality', 'stop'):
            row.update({'city_name': 'Import Test City', 'city_kind': 'CITY'})
        if record_type == 'locality':
            row.update({'locality_name': 'Import Test Locality', 'locality_kind': 'AREA'})
        if record_type == 'stop':
            row.update({
                'locality_name': 'Import Test Locality',
                'locality_kind': 'AREA',
                'stop_name': 'Import Test Stop',
                'stop_code': 'ITS-1',
                'is_pickup': 'true',
            })
        if record_type in ('city', 'locality', 'stop'):
            row.update({
                'latitude': '12.345678',
                'longitude': '45.678901',
                'gps_provenance': 'https://source.example.test/gps',
                'gps_source_name': 'Test-only GPS source',
            })
        row.update(values)
        return row

    def _write_csv(self, rows):
        temp_dir = tempfile.TemporaryDirectory()
        path = Path(temp_dir.name) / 'source.csv'
        with path.open('w', newline='', encoding='utf-8') as output:
            writer = csv.DictWriter(output, fieldnames=self.columns)
            writer.writeheader()
            writer.writerows(rows)
        return temp_dir, path

    def _import_rows(self, rows):
        temp_dir, path = self._write_csv(rows)
        try:
            output = io.StringIO()
            call_command(
                'import_geography',
                str(path),
                stdout=output,
                stderr=io.StringIO(),
            )
            return output.getvalue()
        finally:
            temp_dir.cleanup()

    def test_import_is_idempotent_relationship_aware_and_never_verifies_candidates(self):
        rows = [
            self._row('state'),
            self._row('district'),
            self._row('city'),
            self._row('locality'),
            self._row('stop'),
        ]
        first_run = self._import_rows(rows)
        second_run = self._import_rows(rows)
        self.assertIn('5 created', first_run)
        self.assertIn('5 unchanged', second_run)

        state = State.objects.get(code='ITS')
        district = District.objects.get(state=state)
        city = City.objects.get(district=district)
        locality = Locality.objects.get(city=city)
        stop = BusStop.objects.get(city=city)
        self.assertEqual(stop.locality, locality)
        for model in (State, District, City, Locality, BusStop):
            self.assertEqual(model.objects.filter(is_verified=True).count(), 0)
        self.assertFalse(stop.is_approved_pickup)
        self.assertEqual((State.objects.count(), District.objects.count()), (1, 1))
        self.assertEqual((City.objects.count(), Locality.objects.count(), BusStop.objects.count()), (1, 1, 1))

    def test_import_rejects_verified_status_and_invalid_coordinates_without_partial_writes(self):
        with self.assertRaises(CommandError):
            self._import_rows([self._row('state', verification_status='VERIFIED')])
        self.assertEqual(State.objects.count(), 0)

        with self.assertRaises(CommandError):
            self._import_rows([
                self._row('state'),
                self._row('district'),
                self._row('city', latitude='91'),
            ])
        self.assertEqual(State.objects.count(), 0)

    def test_import_preserves_existing_verified_record(self):
        admin = User.objects.create_user(
            email='geo-import-admin@example.com',
            password='GeoPass!2026',
            role=User.Role.ADMIN,
        )
        State.objects.create(
            name='Import Test State',
            code='ITS',
            is_verified=True,
            verified_by=admin,
            provenance='https://verified.example.test/state',
            provenance_name='Verified source',
            verification_notes='Reviewed by an administrator.',
        )

        self._import_rows([self._row('state')])

        state = State.objects.get(code='ITS')
        self.assertTrue(state.is_verified)
        self.assertEqual(state.verified_by, admin)
        self.assertEqual(state.provenance, 'https://verified.example.test/state')
