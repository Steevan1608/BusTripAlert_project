"""URL routing for BusTripAlert authentication, profile, and role dashboards."""

from django.urls import path

from apps.accounts import views

app_name = 'accounts'

urlpatterns = [
    # Root URL renders login for unauthenticated users, or redirects to dashboard
    path('', views.home_or_login_view, name='home'),

    # Authentication
    path('accounts/register/', views.register_view, name='register'),
    path('accounts/login/', views.login_view, name='login'),
    path('accounts/logout/', views.logout_view, name='logout'),

    # Password Management & Reset
    path(
        'accounts/forgot-password/',
        views.CustomPasswordResetView.as_view(),
        name='forgot_password',
    ),
    path(
        'accounts/forgot-password/done/',
        views.CustomPasswordResetDoneView.as_view(),
        name='forgot_password_done',
    ),
    path(
        'accounts/reset-password/<uidb64>/<token>/',
        views.CustomPasswordResetConfirmView.as_view(),
        name='reset_password_confirm',
    ),
    path(
        'accounts/reset-password/complete/',
        views.CustomPasswordResetCompleteView.as_view(),
        name='reset_password_complete',
    ),
    path('accounts/change-password/', views.change_password_view, name='change_password'),

    # Profile Management
    path('accounts/profile/', views.profile_view, name='profile'),

    # Role-Based Dashboards
    path('dashboard/', views.dashboard_redirect_view, name='dashboard_redirect'),
    path('dashboard/passenger/', views.passenger_dashboard_view, name='passenger_dashboard'),
    path('dashboard/operator/', views.operator_dashboard_view, name='operator_dashboard'),
    path('dashboard/admin/', views.admin_dashboard_view, name='admin_dashboard'),

    # Admin User Management Foundation
    path('dashboard/admin/users/', views.admin_user_list_view, name='admin_user_list'),
    path('dashboard/admin/operators/', views.admin_operator_list_view, name='admin_operator_list'),
    path('dashboard/admin/users/create/', views.admin_user_create_view, name='admin_user_create'),
    path(
        'dashboard/admin/users/<int:user_id>/toggle-active/',
        views.admin_toggle_user_active_view,
        name='admin_toggle_user_active',
    ),
]
