from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.buses.models import Bus
from apps.operators.models import OperatorProfile
from apps.routes.models import Route


class RouteAndScheduleAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client_api = APIClient()
        self.operator = User.objects.create_user(
            email='routes@example.com',
            password='RoutePass!2026',
            name='Route Operator',
            role=User.Role.OPERATOR,
        )
        self.profile = OperatorProfile.objects.create(
            user=self.operator,
            company_name='Route Express',
            license_number='ROUTE-001',
            approval_status=OperatorProfile.ApprovalStatus.APPROVED,
        )
        self.bus = Bus.objects.create(
            operator=self.profile,
            registration_number='TS-R-1001',
            name='Route Bus',
            total_seats=40,
        )
        self.route = Route.objects.create(
            operator=self.profile,
            name='Hyderabad to Vijayawada',
            origin='Hyderabad',
            destination='Vijayawada',
            distance_km='272.00',
            estimated_duration_minutes=360,
        )

    def test_operator_cannot_add_freeform_stops_or_schedule_unapproved_route(self):
        self.client_api.force_authenticate(user=self.operator)
        stop = self.client_api.post(f'/api/v1/routes/{self.route.id}/stops/', {
            'name': 'NTR Stadium',
            'sequence': 1,
            'is_boarding_point': True,
        }, format='json')
        self.assertEqual(stop.status_code, 400)

        departure = timezone.now() + timedelta(days=1)
        schedule = self.client_api.post('/api/v1/routes/schedules/', {
            'route': self.route.id,
            'bus': self.bus.id,
            'departure_at': departure.isoformat(),
            'arrival_at': (departure + timedelta(hours=6)).isoformat(),
            'fare': '850.00',
        }, format='json')
        self.assertEqual(schedule.status_code, 400)

    def test_schedule_rejects_route_and_bus_from_different_operator(self):
        other = User.objects.create_user(
            email='otherroute@example.com',
            password='RoutePass!2026',
            name='Other Route',
            role=User.Role.OPERATOR,
        )
        other_profile = OperatorProfile.objects.create(
            user=other,
            company_name='Other Route',
            license_number='ROUTE-002',
            approval_status=OperatorProfile.ApprovalStatus.APPROVED,
        )
        other_route = Route.objects.create(
            operator=other_profile,
            name='Other',
            origin='A',
            destination='B',
            distance_km='10',
            estimated_duration_minutes=30,
        )
        departure = timezone.now() + timedelta(days=2)
        self.client_api.force_authenticate(user=self.operator)
        response = self.client_api.post('/api/v1/routes/schedules/', {
            'route': other_route.id,
            'bus': self.bus.id,
            'departure_at': departure.isoformat(),
            'arrival_at': (departure + timedelta(hours=1)).isoformat(),
            'fare': '100',
        }, format='json')
        self.assertEqual(response.status_code, 400)
