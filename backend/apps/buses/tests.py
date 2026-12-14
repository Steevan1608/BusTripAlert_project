from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.operators.models import OperatorProfile
from apps.buses.models import Bus


class BusAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client_api = APIClient()
        self.operator = User.objects.create_user(
            email='fleet@example.com',
            password='FleetPass!2026',
            name='Fleet Operator',
            role=User.Role.OPERATOR,
        )
        self.profile = OperatorProfile.objects.create(
            user=self.operator,
            company_name='Fleet Express',
            license_number='FLEET-001',
            approval_status=OperatorProfile.ApprovalStatus.APPROVED,
        )

    def test_operator_creates_and_owns_bus(self):
        self.client_api.force_authenticate(user=self.operator)
        response = self.client_api.post('/api/v1/buses/', {
            'registration_number': 'ts 01 ab 1001',
            'name': 'Express 1',
            'bus_type': 'AC',
            'total_seats': 42,
            'seat_layout': {'rows': 14},
            'amenities': ['wifi'],
        }, format='json')
        self.assertEqual(response.status_code, 201)
        bus = Bus.objects.get(registration_number='TS 01 AB 1001')
        self.assertEqual(bus.operator, self.profile)

    def test_operator_cannot_access_another_operator_bus(self):
        other = User.objects.create_user(
            email='otherfleet@example.com',
            password='FleetPass!2026',
            name='Other Fleet',
            role=User.Role.OPERATOR,
        )
        other_profile = OperatorProfile.objects.create(
            user=other,
            company_name='Other Fleet',
            license_number='FLEET-002',
            approval_status=OperatorProfile.ApprovalStatus.APPROVED,
        )
        bus = Bus.objects.create(
            operator=other_profile,
            registration_number='TS-OTHER-1',
            name='Other Bus',
            total_seats=30,
        )
        self.client_api.force_authenticate(user=self.operator)
        self.assertEqual(self.client_api.get(f'/api/v1/buses/{bus.id}/').status_code, 403)
