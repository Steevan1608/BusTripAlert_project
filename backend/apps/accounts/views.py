"""Authentication, profile management, RBAC dashboards, and admin user management views."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.forms import (
    AdminUserCreationForm,
    CustomPasswordChangeForm,
    CustomPasswordResetForm,
    CustomSetPasswordForm,
    EmailAuthenticationForm,
    PassengerRegistrationForm,
    ProfileUpdateForm,
)
from apps.accounts.models import User
from apps.accounts.permissions import admin_required, operator_required, passenger_required
from apps.accounts.rate_limit import (
    clear_failed_logins,
    is_login_rate_limited,
    record_failed_login,
)


def _get_safe_redirect_url(request, candidate: str | None) -> str | None:
    """Validate next redirect URL against current host to prevent open redirects."""
    if not candidate:
        return None
    if url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return None


@never_cache
def home_or_login_view(request):
    """Display login page on `/` for guests, or redirect authenticated users to their dashboard."""
    if request.user.is_authenticated:
        return redirect(request.user.get_dashboard_url_name())
    return login_view(request)


@never_cache
@require_http_methods(['GET', 'POST'])
def register_view(request):
    """Public registration endpoint strictly provisioning PASSENGER accounts."""
    if request.user.is_authenticated:
        return redirect(request.user.get_dashboard_url_name())

    if request.method == 'POST':
        form = PassengerRegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Registration successful! You can now sign in with your email and password.',
            )
            return redirect('accounts:login')
        messages.error(request, 'Please correct the highlighted errors below.')
    else:
        form = PassengerRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


@never_cache
@require_http_methods(['GET', 'POST'])
def login_view(request):
    """Session-based email/password login with rate limiting and role-based redirects."""
    if request.user.is_authenticated:
        return redirect(request.user.get_dashboard_url_name())

    next_url = request.POST.get('next') or request.GET.get('next') or ''

    if request.method == 'POST':
        attempted_email = (request.POST.get('email') or '').strip().lower()
        form = EmailAuthenticationForm(request=request, data=request.POST)

        is_limited, retry_seconds = is_login_rate_limited(request, attempted_email)
        if is_limited:
            minutes = max(1, (retry_seconds + 59) // 60)
            form.add_error(
                None,
                f'Too many failed login attempts. Please wait about {minutes} minute(s) and try again.',
            )
            return render(
                request,
                'accounts/login.html',
                {'form': form, 'next': next_url},
                status=429,
            )

        if form.is_valid():
            user = form.get_user()
            clear_failed_logins(request, user.email)
            login(request, user)

            if not form.cleaned_data.get('remember_me'):
                request.session.set_expiry(0)
            else:
                request.session.set_expiry(settings.SESSION_COOKIE_AGE)

            messages.success(request, f'Welcome back, {user.get_short_name()}!')
            safe_next = _get_safe_redirect_url(request, next_url)
            if safe_next:
                return redirect(safe_next)
            return redirect(user.get_dashboard_url_name())

        record_failed_login(request, attempted_email)
    else:
        form = EmailAuthenticationForm(request=request)

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


@never_cache
@require_http_methods(['GET', 'POST'])
def logout_view(request):
    """Clear authenticated session on POST and render logout confirmation on GET."""
    if request.method == 'POST':
        if request.user.is_authenticated:
            logout(request)
            messages.success(request, 'You have been signed out securely.')
        return redirect('accounts:login')

    return render(request, 'accounts/logout.html')


class CustomPasswordResetView(auth_views.PasswordResetView):
    """Forgot-password flow sending a time-limited token email."""

    template_name = 'accounts/forgot_password.html'
    email_template_name = 'accounts/password_reset_email.html'
    subject_template_name = 'accounts/password_reset_subject.txt'
    form_class = CustomPasswordResetForm
    success_url = reverse_lazy('accounts:forgot_password_done')


class CustomPasswordResetDoneView(auth_views.PasswordResetDoneView):
    """Confirmation notice after submitting forgot-password email."""

    template_name = 'accounts/forgot_password_done.html'


class CustomPasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    """Token verification and new-password submission view."""

    template_name = 'accounts/reset_password.html'
    form_class = CustomSetPasswordForm
    success_url = reverse_lazy('accounts:reset_password_complete')


class CustomPasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    """Final confirmation after password reset completes."""

    template_name = 'accounts/reset_password_complete.html'


@never_cache
@login_required
@require_http_methods(['GET', 'POST'])
def change_password_view(request):
    """Authenticated password update verifying current password and preserving session."""
    if request.method == 'POST':
        form = CustomPasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Your password has been updated securely.')
            return redirect('accounts:profile')
        messages.error(request, 'Could not update password. Please check the errors below.')
    else:
        form = CustomPasswordChangeForm(user=request.user)

    return render(request, 'accounts/change_password.html', {'form': form})


@never_cache
@login_required
@require_http_methods(['GET', 'POST'])
def profile_view(request):
    """Allow authenticated users to view email/role and update name/phone_number."""
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:profile')
        messages.error(request, 'Please fix the errors in your profile details.')
    else:
        form = ProfileUpdateForm(instance=request.user)

    return render(request, 'accounts/profile.html', {'form': form})


@login_required
def dashboard_redirect_view(request):
    """Route any authenticated user to their role-specific dashboard."""
    return redirect(request.user.get_dashboard_url_name())


@never_cache
@passenger_required
def passenger_dashboard_view(request):
    """Passenger workspace dashboard."""
    return render(request, 'dashboards/passenger_dashboard.html')


@never_cache
@operator_required
def operator_dashboard_view(request):
    """Operator workspace dashboard."""
    return render(request, 'dashboards/operator_dashboard.html')


@never_cache
@admin_required
def admin_dashboard_view(request):
    """Admin dashboard displaying real database user metrics and user management links."""
    stats = User.objects.aggregate(
        total_users=Count('id'),
        total_passengers=Count('id', filter=Q(role=User.Role.PASSENGER)),
        total_operators=Count('id', filter=Q(role=User.Role.OPERATOR)),
        active_users=Count('id', filter=Q(is_active=True)),
    )
    recent_users = User.objects.order_by('-date_joined')[:8]
    context = {
        **stats,
        'recent_users': recent_users,
    }
    return render(request, 'dashboards/admin_dashboard.html', context)


def _render_admin_user_directory(request, fixed_role: str | None = None, page_title: str = 'User Management'):
    """Shared helper for Admin user directory and operator directory views."""
    query = (request.GET.get('q') or '').strip()
    selected_role = fixed_role or (request.GET.get('role') or '').strip()
    selected_status = (request.GET.get('status') or '').strip()

    users_qs = User.objects.all().order_by('-date_joined')
    if query:
        users_qs = users_qs.filter(Q(name__icontains=query) | Q(email__icontains=query))
    if selected_role in User.Role.values:
        users_qs = users_qs.filter(role=selected_role)
    if selected_status == 'active':
        users_qs = users_qs.filter(is_active=True)
    elif selected_status == 'inactive':
        users_qs = users_qs.filter(is_active=False)

    context = {
        'users': users_qs[:100],
        'query': query,
        'selected_role': selected_role,
        'selected_status': selected_status,
        'role_choices': User.Role.choices,
        'fixed_role': bool(fixed_role),
        'page_title': page_title,
    }
    return render(request, 'accounts/admin_user_list.html', context)


@never_cache
@admin_required
def admin_user_list_view(request):
    """Admin user directory with role, status, and search filters."""
    return _render_admin_user_directory(request, page_title='User Management')


@never_cache
@admin_required
def admin_operator_list_view(request):
    """Admin operator directory filtered to OPERATOR accounts."""
    return _render_admin_user_directory(
        request,
        fixed_role=User.Role.OPERATOR,
        page_title='Operator Management',
    )


@never_cache
@admin_required
@require_http_methods(['GET', 'POST'])
def admin_user_create_view(request):
    """Allow trusted admins to create Passenger, Operator, or Admin accounts."""
    if request.method == 'POST':
        form = AdminUserCreationForm(request.POST)
        if form.is_valid():
            created_user = form.save()
            messages.success(
                request,
                f'Created {created_user.get_role_display()} account for {created_user.email}.',
            )
            return redirect('accounts:admin_user_list')
        messages.error(request, 'Could not create user account. Review errors below.')
    else:
        form = AdminUserCreationForm()

    return render(request, 'accounts/admin_user_create.html', {'form': form})


@never_cache
@admin_required
@require_POST
def admin_toggle_user_active_view(request, user_id: int):
    """Activate or deactivate another user account safely."""
    target_user = get_object_or_404(User, pk=user_id)
    if target_user.pk == request.user.pk:
        messages.error(request, 'You cannot deactivate your own active administrator account.')
    elif target_user.is_superuser and not request.user.is_superuser:
        messages.error(request, 'Only a superuser may change another superuser status.')
    else:
        target_user.is_active = not target_user.is_active
        target_user.save(update_fields=['is_active'])
        state_text = 'activated' if target_user.is_active else 'deactivated'
        messages.success(request, f'Account {target_user.email} has been {state_text}.')

    safe_next = _get_safe_redirect_url(request, request.POST.get('next'))
    return redirect(safe_next or 'accounts:admin_user_list')
