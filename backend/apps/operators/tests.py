"""Automated tests for Operator registration, OperatorProfile ownership, and approval gating."""

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.operators.models import OperatorProfile


class OperatorRegistrationAndApprovalTests(TestCase):
    """Verify operator registration, profile creation, ownership, and pending approval checks."""

    def setUp(self):
        cache.clear()
        self.client_api = APIClient()
        self.register_url = reverse('operators_api:register')
        self.account_op_register_url = reverse('accounts_api:register_operator')

        self.passenger = User.objects.create_user(
            email='passenger.optest@example.com',
            password='StrongPass!2026',
            name='Passenger Tester',
            role=User.Role.PASSENGER,
        )
        self.admin = User.objects.create_user(
            email='admin.optest@example.com',
            password='StrongPass!2026',
            name='Admin Tester',
            role=User.Role.ADMIN,
            is_staff=True,
        )

    def _register_operator(self, email: str, license_no: str, company: str, endpoint=None):
        return self.client_api.post(
            endpoint or self.register_url,
            data={
                'name': f'{company} Manager',
                'email': email,
                'phone_number': '+91 9876543210',
                'password': 'OperatorPass!2026',
                'confirm_password': 'OperatorPass!2026',
                'company_name': company,
                'license_number': license_no,
                'contact_phone': '+91 9876543211',
                'headquarters_address': 'Hyderabad Transit Hub',
            },
            format='json',
        )

    def test_operator_registration_creates_user_and_pending_profile(self):
        resp = self._register_operator(
            'alpha.travels@example.com',
            'TS-OP-1001',
            'Alpha Travels',
            endpoint=self.account_op_register_url,
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data['success'])

        user = User.objects.get(email='alpha.travels@example.com')
        self.assertEqual(user.role, User.Role.OPERATOR)
        self.assertFalse(user.is_staff)

        profile = OperatorProfile.objects.get(user=user)
        self.assertEqual(profile.company_name, 'Alpha Travels')
        self.assertEqual(profile.license_number, 'TS-OP-1001')
        self.assertEqual(profile.approval_status, OperatorProfile.ApprovalStatus.PENDING)
        self.assertTrue(profile.is_pending)
        self.assertFalse(profile.is_approved)

    def test_operator_registration_rejects_self_approval_and_duplicate_license(self):
        bad_resp = self.client_api.post(
            self.register_url,
            data={
                'name': 'Sneaky Operator',
                'email': 'sneaky.op@example.com',
                'password': 'OperatorPass!2026',
                'confirm_password': 'OperatorPass!2026',
                'company_name': 'Sneaky Fleet',
                'license_number': 'TS-OP-9999',
                'approval_status': 'APPROVED',
            },
            format='json',
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email='sneaky.op@example.com').exists())

        first = self._register_operator('op1@example.com', 'LIC-SHARED-1', 'Fleet One')
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        dup_lic = self._register_operator('op2@example.com', 'lic-shared-1', 'Fleet Two')
        self.assertEqual(dup_lic.status_code, status.HTTP_400_BAD_REQUEST)

    def test_operator_ownership_isolation(self):
        self._register_operator('owner.a@example.com', 'LIC-A-101', 'Operator A')
        self._register_operator('owner.b@example.com', 'LIC-B-202', 'Operator B')

        op_a = User.objects.get(email='owner.a@example.com')
        op_b = User.objects.get(email='owner.b@example.com')
        profile_a = op_a.operator_profile
        detail_a_url = reverse('operators_api:profile_detail', args=[profile_a.id])

        # Operator A can read and update their own OperatorProfile
        self.client_api.force_authenticate(user=op_a)
        own_get = self.client_api.get(detail_a_url)
        self.assertEqual(own_get.status_code, status.HTTP_200_OK)
        own_patch = self.client_api.patch(
            detail_a_url,
            data={'company_name': 'Operator A Express'},
            format='json',
        )
        self.assertEqual(own_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(own_patch.data['data']['operator_profile']['company_name'], 'Operator A Express')

        # Operator A cannot self-approve via profile patch
        self_approve = self.client_api.patch(
            detail_a_url,
            data={'approval_status': OperatorProfile.ApprovalStatus.APPROVED},
            format='json',
        )
        self.assertEqual(self_approve.status_code, status.HTTP_400_BAD_REQUEST)

        # Operator B cannot read or modify Operator A's profile (403 Forbidden)
        self.client_api.force_authenticate(user=op_b)
        self.assertEqual(self.client_api.get(detail_a_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client_api.patch(detail_a_url, data={'company_name': 'Hijack'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Passenger cannot access Operator A's profile (403 Forbidden)
        self.client_api.force_authenticate(user=self.passenger)
        self.assertEqual(self.client_api.get(detail_a_url).status_code, status.HTTP_403_FORBIDDEN)

        # Admin can inspect Operator A's profile
        self.client_api.force_authenticate(user=self.admin)
        self.assertEqual(self.client_api.get(detail_a_url).status_code, status.HTTP_200_OK)

    def test_admin_cannot_approve_or_reject_own_operator_profile(self):
        self._register_operator('hybrid.admin@example.com', 'LIC-HYBRID-1', 'Hybrid Fleet')
        hybrid = User.objects.get(email='hybrid.admin@example.com')
        hybrid.role = User.Role.ADMIN
        hybrid.is_staff = True
        hybrid.save(update_fields=['role', 'is_staff'])

        approve_url = reverse('operators_api:profile_approve', args=[hybrid.operator_profile.id])
        reject_url = reverse('operators_api:profile_reject', args=[hybrid.operator_profile.id])
        self.client_api.force_authenticate(user=hybrid)

        approve_resp = self.client_api.post(approve_url)
        reject_resp = self.client_api.post(reject_url, data={'reason': 'Test'}, format='json')
        self.assertEqual(approve_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(reject_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_pending_operator_blocked_until_admin_approval(self):
        self._register_operator('pending.op@example.com', 'LIC-PEND-1', 'Pending Fleet')
        self._register_operator('reject.op@example.com', 'LIC-REJ-2', 'Rejected Fleet')

        pending_op = User.objects.get(email='pending.op@example.com')
        rejected_op = User.objects.get(email='reject.op@example.com')
        workspace_url = reverse('operators_api:workspace')

        # Pending operator can read own profile (/me/) but cannot access approved workspace
        self.client_api.force_authenticate(user=pending_op)
        self.assertEqual(self.client_api.get(reverse('operators_api:my_profile')).status_code, status.HTTP_200_OK)
        blocked_ws = self.client_api.get(workspace_url)
        self.assertEqual(blocked_ws.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn('pending administrator approval', blocked_ws.data['message'].lower())

        # Non-admin cannot approve an operator
        approve_url = reverse('operators_api:profile_approve', args=[pending_op.operator_profile.id])
        self.assertEqual(self.client_api.post(approve_url).status_code, status.HTTP_403_FORBIDDEN)

        # Admin approves pending_op and rejects rejected_op
        self.client_api.force_authenticate(user=self.admin)
        approve_resp = self.client_api.post(approve_url)
        self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            approve_resp.data['data']['operator_profile']['approval_status'],
            OperatorProfile.ApprovalStatus.APPROVED,
        )

        reject_url = reverse('operators_api:profile_reject', args=[rejected_op.operator_profile.id])
        reject_resp = self.client_api.post(
            reject_url,
            data={'reason': 'Invalid transport permit'},
            format='json',
        )
        self.assertEqual(reject_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            reject_resp.data['data']['operator_profile']['approval_status'],
            OperatorProfile.ApprovalStatus.REJECTED,
        )

        # Approved operator can now access operational workspace
        self.client_api.force_authenticate(user=pending_op)
        allowed_ws = self.client_api.get(workspace_url)
        self.assertEqual(allowed_ws.status_code, status.HTTP_200_OK)
        self.assertTrue(allowed_ws.data['data']['capabilities']['can_manage_fleet'])

        # Rejected operator stays blocked
        self.client_api.force_authenticate(user=rejected_op)
        rejected_ws = self.client_api.get(workspace_url)
        self.assertEqual(rejected_ws.status_code, status.HTTP_403_FORBIDDEN)
