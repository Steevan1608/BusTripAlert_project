from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.bookings.models import JourneyRequest
from apps.geography.models import BusStop, City, District, State


class JourneyRequestAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='journey-passenger@example.com',
            password='JourneyStrong!2026',
            role=User.Role.PASSENGER,
        )
        self.city = City.objects.create(
            district=District.objects.create(
                state=State.objects.create(name='Journey State', code='JS'),
                name='Journey District',
            ),
            name='Journey City',
            kind=City.LocationKind.CITY,
        )
        self.pickup = BusStop.objects.create(
            city=self.city,
            name='Pandit Nehru Bus Station',
            code='AP-VJA-001',
            source_type='DEMO_DATA',
            provenance='DEMO_DATA',
            is_pickup=True,
        )
        self.destination = BusStop.objects.create(
            city=self.city,
            name='MGBS Hyderabad',
            code='TS-HYD-001',
            source_type='DEMO_DATA',
            provenance='DEMO_DATA',
            is_pickup=True,
        )
        self.client_api = APIClient()
        self.client_api.force_authenticate(user=self.user)

    def test_saves_csv_demo_journey_request_and_lists_only_current_users_records(self):
        response = self.client_api.post('/api/v1/bookings/journey-requests/', {
            'pickup_stop': self.pickup.pk,
            'destination_stop': self.destination.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        saved = JourneyRequest.objects.get()
        self.assertEqual(saved.user, self.user)
        self.assertTrue(saved.is_demo)
        self.assertEqual(saved.pickup_stop, self.pickup)
        self.assertEqual(saved.destination_stop, self.destination)
        self.assertIn('not a booking', response.data['message'].lower())

        listed = self.client_api.get('/api/v1/bookings/journey-requests/')
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data['data']['journey_requests']), 1)

        other_user = User.objects.create_user(
            email='other-journey-passenger@example.com',
            password='OtherJourneyStrong!2026',
            role=User.Role.PASSENGER,
        )
        other_client = APIClient()
        other_client.force_authenticate(user=other_user)
        other_list = other_client.get('/api/v1/bookings/journey-requests/')
        self.assertEqual(other_list.data['data']['journey_requests'], [])

    def test_rejects_same_stop_and_mixed_demo_or_unverified_records(self):
        same_stop = self.client_api.post('/api/v1/bookings/journey-requests/', {
            'pickup_stop': self.pickup.pk,
            'destination_stop': self.pickup.pk,
        }, format='json')
        self.assertEqual(same_stop.status_code, 400)

        self.destination.source_type = ''
        self.destination.save(update_fields=['source_type'])
        mixed = self.client_api.post('/api/v1/bookings/journey-requests/', {
            'pickup_stop': self.pickup.pk,
            'destination_stop': self.destination.pk,
        }, format='json')
        self.assertEqual(mixed.status_code, 400)
        self.assertEqual(JourneyRequest.objects.count(), 0)
