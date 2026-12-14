"""Comprehensive automated tests for BusTripAlert architecture, RBAC, web auth, and APIs."""

import re

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User


class CustomUserModelTests(TestCase):
    """Tests for custom User model and UserManager behaviors."""

    def setUp(self):
        cache.clear()

    def test_create_user_defaults_to_passenger_and_hashes_password(self):
        user = User.objects.create_user(
            email='Passenger.One@Example.com',
            password='StrongPass!2026',
            name='Passenger One',
            phone_number='+91 9876543210',
        )
        self.assertEqual(user.email, 'passenger.one@example.com')
        self.assertEqual(user.role, User.Role.PASSENGER)
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertNotEqual(user.password, 'StrongPass!2026')
        self.assertTrue(user.check_password('StrongPass!2026'))

    def test_create_superuser_sets_admin_flags(self):
        admin = User.objects.create_superuser(
            email='super@bustripalert.com',
            password='AdminStrong!2026',
            name='Root Admin',
        )
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_active)

    def test_create_user_rejects_superuser_flag(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email='sneaky@example.com',
                password='StrongPass!2026',
                name='Sneaky',
                is_superuser=True,
            )

    def test_createsuperuser_management_command(self):
        import os
        from django.core.management import call_command

        old_pw = os.environ.get('DJANGO_SUPERUSER_PASSWORD')
        os.environ['DJANGO_SUPERUSER_PASSWORD'] = 'CliSuperPass!9981'
        try:
            call_command(
                'createsuperuser',
                interactive=False,
                email='cliadmin@bustripalert.com',
                name='CLI Admin',
            )
        finally:
            if old_pw is None:
                os.environ.pop('DJANGO_SUPERUSER_PASSWORD', None)
            else:
                os.environ['DJANGO_SUPERUSER_PASSWORD'] = old_pw

        cli_admin = User.objects.get(email='cliadmin@bustripalert.com')
        self.assertEqual(cli_admin.role, User.Role.ADMIN)
        self.assertTrue(cli_admin.is_superuser)
        self.assertTrue(cli_admin.is_staff)


class RegistrationViewTests(TestCase):
    """Registration tests covering validation and role safety."""

    def setUp(self):
        cache.clear()
        self.register_url = reverse('accounts:register')
        self.login_url = reverse('accounts:login')
        self.existing_user = User.objects.create_user(
            email='existing@example.com',
            password='ExistingPass!2026',
            name='Existing User',
        )

    def test_valid_passenger_registration(self):
        response = self.client.post(
            self.register_url,
            data={
                'name': 'Aarav Sharma',
                'email': 'aarav@example.com',
                'phone_number': '+91 9876543210',
                'password': 'SecureBus!2026',
                'confirm_password': 'SecureBus!2026',
            },
        )
        self.assertRedirects(response, self.login_url)
        created = User.objects.get(email='aarav@example.com')
        self.assertEqual(created.role, User.Role.PASSENGER)
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertTrue(created.check_password('SecureBus!2026'))

    def test_duplicate_email_rejected(self):
        response = self.client.post(
            self.register_url,
            data={
                'name': 'Another User',
                'email': 'EXISTING@example.com',
                'password': 'SecureBus!2026',
                'confirm_password': 'SecureBus!2026',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(email__iexact='existing@example.com').count(), 1)

    def test_invalid_email_rejected(self):
        response = self.client.post(
            self.register_url,
            data={
                'name': 'Bad Email',
                'email': 'not-an-email',
                'password': 'SecureBus!2026',
                'confirm_password': 'SecureBus!2026',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(name='Bad Email').exists())

    def test_password_mismatch_rejected(self):
        response = self.client.post(
            self.register_url,
            data={
                'name': 'Mismatch User',
                'email': 'mismatch@example.com',
                'password': 'SecureBus!2026',
                'confirm_password': 'DifferentPass!2026',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email='mismatch@example.com').exists())

    def test_weak_password_rejected(self):
        response = self.client.post(
            self.register_url,
            data={
                'name': 'Weak Pass User',
                'email': 'weak@example.com',
                'password': '123',
                'confirm_password': '123',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email='weak@example.com').exists())

    def test_normal_registration_cannot_create_admin_or_operator(self):
        response = self.client.post(
            self.register_url,
            data={
                'name': 'Privilege Test',
                'email': 'privesc@example.com',
                'password': 'SecureBus!2026',
                'confirm_password': 'SecureBus!2026',
                'role': 'ADMIN',
                'is_staff': 'true',
                'is_superuser': 'true',
            },
        )
        self.assertRedirects(response, self.login_url)
        created = User.objects.get(email='privesc@example.com')
        self.assertEqual(created.role, User.Role.PASSENGER)
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)


class LoginAndLogoutViewTests(TestCase):
    """Login, root URL, rate limiting, and logout tests."""

    def setUp(self):
        cache.clear()
        self.passenger = User.objects.create_user(
            email='passenger@example.com',
            password='PassengerPass!2026',
            name='Priya Passenger',
            role=User.Role.PASSENGER,
        )
        self.operator = User.objects.create_user(
            email='operator@example.com',
            password='OperatorPass!2026',
            name='Omkar Operator',
            role=User.Role.OPERATOR,
        )
        self.admin = User.objects.create_user(
            email='admin@example.com',
            password='AdminPass!2026',
            name='Ananya Admin',
            role=User.Role.ADMIN,
            is_staff=True,
        )
        self.inactive_user = User.objects.create_user(
            email='inactive@example.com',
            password='InactivePass!2026',
            name='Inactive User',
            is_active=False,
        )

    def test_root_url_shows_login_for_guest_and_redirects_authenticated(self):
        guest_resp = self.client.get(reverse('accounts:home'))
        self.assertEqual(guest_resp.status_code, 200)
        self.assertContains(guest_resp, 'BusTripAlert')
        self.assertContains(guest_resp, 'Sign In')

        self.client.force_login(self.passenger)
        auth_resp = self.client.get(reverse('accounts:home'))
        self.assertRedirects(auth_resp, reverse('accounts:passenger_dashboard'))

    def test_correct_credentials_role_based_redirects(self):
        cases = [
            (self.passenger, 'PassengerPass!2026', 'accounts:passenger_dashboard'),
            (self.operator, 'OperatorPass!2026', 'accounts:operator_dashboard'),
            (self.admin, 'AdminPass!2026', 'accounts:admin_dashboard'),
        ]
        for user, password, expected_url_name in cases:
            self.client.logout()
            resp = self.client.post(
                reverse('accounts:login'),
                data={'email': user.email, 'password': password},
            )
            self.assertRedirects(resp, reverse(expected_url_name))

    def test_incorrect_password_and_unknown_email_fail(self):
        wrong_pw = self.client.post(
            reverse('accounts:login'),
            data={'email': self.passenger.email, 'password': 'WrongPassword!1'},
        )
        self.assertEqual(wrong_pw.status_code, 200)
        self.assertContains(wrong_pw, 'Invalid email address or password.')
        self.assertNotIn('_auth_user_id', self.client.session)

        unknown_email = self.client.post(
            reverse('accounts:login'),
            data={'email': 'nobody@example.com', 'password': 'PassengerPass!2026'},
        )
        self.assertEqual(unknown_email.status_code, 200)
        self.assertContains(unknown_email, 'Invalid email address or password.')

    def test_inactive_user_cannot_login(self):
        resp = self.client.post(
            reverse('accounts:login'),
            data={'email': self.inactive_user.email, 'password': 'InactivePass!2026'},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'inactive')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_rate_limiting_blocks_after_max_attempts(self):
        for _ in range(5):
            self.client.post(
                reverse('accounts:login'),
                data={'email': self.passenger.email, 'password': 'BadPassword!99'},
            )
        blocked_resp = self.client.post(
            reverse('accounts:login'),
            data={'email': self.passenger.email, 'password': 'PassengerPass!2026'},
        )
        self.assertEqual(blocked_resp.status_code, 429)
        self.assertContains(blocked_resp, 'Too many failed login attempts', status_code=429)

    def test_logout_clears_session_and_blocks_protected_dashboards(self):
        self.client.force_login(self.passenger)
        dash_resp = self.client.get(reverse('accounts:passenger_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)

        logout_resp = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(logout_resp, reverse('accounts:login'))
        self.assertNotIn('_auth_user_id', self.client.session)

        after_logout_dash = self.client.get(reverse('accounts:passenger_dashboard'))
        self.assertRedirects(
            after_logout_dash,
            f"{reverse('accounts:login')}?next={reverse('accounts:passenger_dashboard')}",
        )


class AuthorizationRBACTests(TestCase):
    """Server-side RBAC checks across all role dashboards and admin views."""

    def setUp(self):
        cache.clear()
        self.passenger = User.objects.create_user(
            email='p1@example.com',
            password='Password!2026',
            name='Passenger One',
            role=User.Role.PASSENGER,
        )
        self.operator = User.objects.create_user(
            email='op1@example.com',
            password='Password!2026',
            name='Operator One',
            role=User.Role.OPERATOR,
        )
        self.admin = User.objects.create_user(
            email='ad1@example.com',
            password='Password!2026',
            name='Admin One',
            role=User.Role.ADMIN,
            is_staff=True,
        )

    def test_anonymous_cannot_access_protected_dashboards(self):
        for url_name in (
            'accounts:passenger_dashboard',
            'accounts:operator_dashboard',
            'accounts:admin_dashboard',
            'accounts:admin_user_list',
        ):
            target = reverse(url_name)
            resp = self.client.get(target)
            self.assertRedirects(resp, f"{reverse('accounts:login')}?next={target}")

    def test_passenger_cannot_access_operator_or_admin_dashboards(self):
        self.client.force_login(self.passenger)
        self.assertEqual(self.client.get(reverse('accounts:passenger_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:operator_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:admin_user_list')).status_code, 403)

    def test_operator_cannot_access_admin_or_passenger_dashboards(self):
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(reverse('accounts:operator_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:passenger_dashboard')).status_code, 403)

    def test_admin_can_access_admin_pages_with_real_counts(self):
        self.client.force_login(self.admin)
        dash = self.client.get(reverse('accounts:admin_dashboard'))
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.context['total_users'], 3)
        self.assertEqual(dash.context['total_passengers'], 1)
        self.assertEqual(dash.context['total_operators'], 1)
        self.assertEqual(dash.context['active_users'], 3)

        self.assertEqual(self.client.get(reverse('accounts:admin_user_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:admin_operator_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:admin_user_create')).status_code, 200)


class PasswordResetProfileAndAdminTests(TestCase):
    """Tests for forgot/reset password, change password, profile update, and Django Admin."""

    def setUp(self):
        cache.clear()
        self.passenger = User.objects.create_user(
            email='resetuser@example.com',
            password='OldPassword!2026',
            name='Reset User',
            phone_number='+91 9000011111',
            role=User.Role.PASSENGER,
        )
        self.superuser = User.objects.create_superuser(
            email='rootadmin@example.com',
            password='Str0ngTransit#9482',
            name='Super User',
        )

    def test_forgot_and_reset_password_flow(self):
        forgot_resp = self.client.post(
            reverse('accounts:forgot_password'),
            data={'email': self.passenger.email},
        )
        self.assertRedirects(forgot_resp, reverse('accounts:forgot_password_done'))
        self.assertEqual(len(mail.outbox), 1)

        body = mail.outbox[0].body
        match = re.search(r'/accounts/reset-password/[^/\s]+/[^/\s]+/', body)
        self.assertIsNotNone(match, f'Reset URL missing from email body: {body}')
        reset_path = match.group(0)

        confirm_get = self.client.get(reset_path, follow=True)
        self.assertEqual(confirm_get.status_code, 200)
        final_reset_url = confirm_get.request['PATH_INFO']

        reset_post = self.client.post(
            final_reset_url,
            data={
                'new_password1': 'BrandNewPass!2026',
                'new_password2': 'BrandNewPass!2026',
            },
        )
        self.assertRedirects(reset_post, reverse('accounts:reset_password_complete'))
        self.passenger.refresh_from_db()
        self.assertTrue(self.passenger.check_password('BrandNewPass!2026'))

    def test_change_password_and_profile_update(self):
        self.client.force_login(self.passenger)

        # Profile update ignores any attempts to change role or email
        profile_resp = self.client.post(
            reverse('accounts:profile'),
            data={
                'name': 'Updated Passenger',
                'phone_number': '+91 9123456789',
                'role': 'ADMIN',
                'email': 'hacked@example.com',
            },
        )
        self.assertRedirects(profile_resp, reverse('accounts:profile'))
        self.passenger.refresh_from_db()
        self.assertEqual(self.passenger.name, 'Updated Passenger')
        self.assertEqual(self.passenger.phone_number, '+91 9123456789')
        self.assertEqual(self.passenger.role, User.Role.PASSENGER)
        self.assertEqual(self.passenger.email, 'resetuser@example.com')

        # Change password verifies old password and keeps session valid
        pw_resp = self.client.post(
            reverse('accounts:change_password'),
            data={
                'old_password': 'OldPassword!2026',
                'new_password1': 'UpdatedPass!2026',
                'new_password2': 'UpdatedPass!2026',
            },
        )
        self.assertRedirects(pw_resp, reverse('accounts:profile'))
        self.passenger.refresh_from_db()
        self.assertTrue(self.passenger.check_password('UpdatedPass!2026'))

    def test_django_admin_access_and_user_changelist(self):
        self.client.force_login(self.passenger)
        self.assertEqual(self.client.get('/admin/accounts/user/').status_code, 302)

        self.client.force_login(self.superuser)
        changelist = self.client.get('/admin/accounts/user/')
        self.assertEqual(changelist.status_code, 200)
        self.assertContains(changelist, self.passenger.email)
        self.assertEqual(self.client.get('/admin/accounts/user/add/').status_code, 200)

    def test_admin_can_provision_operator_and_toggle_user_active(self):
        self.client.force_login(self.superuser)
        create_resp = self.client.post(
            reverse('accounts:admin_user_create'),
            data={
                'name': 'City Express Operator',
                'email': 'cityexpress@example.com',
                'phone_number': '+91 9876501234',
                'role': User.Role.OPERATOR,
                'is_active': 'on',
                'password': 'OperatorFleet!2026',
                'confirm_password': 'OperatorFleet!2026',
            },
        )
        self.assertRedirects(create_resp, reverse('accounts:admin_user_list'))
        operator = User.objects.get(email='cityexpress@example.com')
        self.assertEqual(operator.role, User.Role.OPERATOR)
        self.assertFalse(operator.is_staff)

        toggle_resp = self.client.post(
            reverse('accounts:admin_toggle_user_active', args=[operator.id]),
        )
        self.assertRedirects(toggle_resp, reverse('accounts:admin_user_list'))
        operator.refresh_from_db()
        self.assertFalse(operator.is_active)


class AuthRESTAPITests(TestCase):
    """REST API tests covering registration, login, profile, password, logout, and RBAC."""

    def setUp(self):
        cache.clear()
        self.api_client = APIClient()
        self.passenger = User.objects.create_user(
            email='apipassenger@example.com',
            password='ApiPassword!2026',
            name='API Passenger',
            phone_number='+91 9811122233',
            role=User.Role.PASSENGER,
        )
        self.operator = User.objects.create_user(
            email='apioperator@example.com',
            password='ApiPassword!2026',
            name='API Operator',
            role=User.Role.OPERATOR,
        )
        self.admin = User.objects.create_user(
            email='apiadmin@example.com',
            password='ApiPassword!2026',
            name='API Admin',
            role=User.Role.ADMIN,
            is_staff=True,
        )

    def test_versioned_registration_and_token_endpoints(self):
        register_resp = self.api_client.post(
            '/api/v1/accounts/register/',
            data={
                'name': 'Versioned API Passenger',
                'email': 'versioned@example.com',
                'password': 'StrongApiPass!2026',
                'confirm_password': 'StrongApiPass!2026',
            },
            format='json',
        )
        self.assertEqual(register_resp.status_code, status.HTTP_201_CREATED)

        login_resp = self.api_client.post(
            '/api/v1/accounts/token/',
            data={
                'email': 'versioned@example.com',
                'password': 'StrongApiPass!2026',
            },
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(login_resp.data['data']['access'])
        self.assertTrue(login_resp.data['data']['refresh'])

    def test_register_api_success_and_validation(self):
        resp = self.api_client.post(
            reverse('accounts_api:register'),
            data={
                'name': 'New API Passenger',
                'email': 'newapi@example.com',
                'phone_number': '+91 9888877777',
                'password': 'StrongApiPass!2026',
                'confirm_password': 'StrongApiPass!2026',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data['success'])
        user_data = resp.data['data']['user']
        self.assertEqual(user_data['role'], User.Role.PASSENGER)
        self.assertNotIn('password', user_data)

        # Duplicate email rejected
        dup_resp = self.api_client.post(
            reverse('accounts_api:register'),
            data={
                'name': 'Dup',
                'email': 'newapi@example.com',
                'password': 'StrongApiPass!2026',
                'confirm_password': 'StrongApiPass!2026',
            },
            format='json',
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(dup_resp.data['success'])

        # Role escalation attempt rejected
        esc_resp = self.api_client.post(
            reverse('accounts_api:register'),
            data={
                'name': 'Admin Attempt',
                'email': 'badadmin@example.com',
                'password': 'StrongApiPass!2026',
                'confirm_password': 'StrongApiPass!2026',
                'role': 'ADMIN',
            },
            format='json',
        )
        self.assertEqual(esc_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email='badadmin@example.com').exists())

    def test_login_profile_update_change_password_and_logout_api(self):
        # Unauthenticated profile blocked
        anon_profile = self.api_client.get(reverse('accounts_api:profile'))
        self.assertIn(anon_profile.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

        # Login with wrong password fails
        bad_login = self.api_client.post(
            reverse('accounts_api:login'),
            data={'email': self.passenger.email, 'password': 'WrongPassword!1'},
            format='json',
        )
        self.assertEqual(bad_login.status_code, status.HTTP_401_UNAUTHORIZED)

        # Valid login succeeds
        login_resp = self.api_client.post(
            reverse('accounts_api:login'),
            data={'email': self.passenger.email, 'password': 'ApiPassword!2026'},
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(login_resp.data['success'])
        self.assertEqual(
            login_resp.data['data']['dashboard_url'],
            reverse('accounts:passenger_dashboard'),
        )
        self.assertNotIn('password', login_resp.data['data']['user'])

        # Profile GET
        profile_resp = self.api_client.get(reverse('accounts_api:profile'))
        self.assertEqual(profile_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_resp.data['data']['user']['email'], self.passenger.email)

        # Profile PUT rejects role modification
        bad_update = self.api_client.put(
            reverse('accounts_api:profile_update'),
            data={'name': 'Hack', 'phone_number': '', 'role': 'ADMIN'},
            format='json',
        )
        self.assertEqual(bad_update.status_code, status.HTTP_400_BAD_REQUEST)

        # Profile PUT valid
        ok_update = self.api_client.put(
            reverse('accounts_api:profile_update'),
            data={'name': 'Updated API Name', 'phone_number': '+91 9700012345'},
            format='json',
        )
        self.assertEqual(ok_update.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_update.data['data']['user']['name'], 'Updated API Name')

        # Change password
        pw_resp = self.api_client.post(
            reverse('accounts_api:change_password'),
            data={
                'current_password': 'ApiPassword!2026',
                'new_password': 'NewApiPassword!2026',
                'confirm_password': 'NewApiPassword!2026',
            },
            format='json',
        )
        self.assertEqual(pw_resp.status_code, status.HTTP_200_OK)
        self.passenger.refresh_from_db()
        self.assertTrue(self.passenger.check_password('NewApiPassword!2026'))

        # Logout clears session
        logout_resp = self.api_client.post(reverse('accounts_api:logout'))
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)
        after_logout = self.api_client.get(reverse('accounts_api:profile'))
        self.assertIn(after_logout.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_api_role_permission_validation(self):
        admin_users_url = reverse('accounts_api:admin_users')

        # Anonymous blocked
        self.assertIn(
            self.api_client.get(admin_users_url).status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

        # Passenger blocked (403)
        self.api_client.force_authenticate(user=self.passenger)
        self.assertEqual(self.api_client.get(admin_users_url).status_code, status.HTTP_403_FORBIDDEN)

        # Operator blocked (403)
        self.api_client.force_authenticate(user=self.operator)
        self.assertEqual(self.api_client.get(admin_users_url).status_code, status.HTTP_403_FORBIDDEN)

        # Admin allowed (200)
        self.api_client.force_authenticate(user=self.admin)
        ok_resp = self.api_client.get(admin_users_url)
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(ok_resp.data['data']['users']), 3)
