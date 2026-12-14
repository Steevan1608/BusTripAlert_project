"""Django Admin configuration for BusTripAlert custom User model."""

from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import BaseUserCreationForm, UserChangeForm

from apps.accounts.models import User


class CustomUserAdminCreationForm(BaseUserCreationForm):
    """Safe admin creation form supporting email login and role selection."""

    class Meta:
        model = User
        fields = (
            'email',
            'name',
            'phone_number',
            'role',
            'is_active',
            'is_staff',
            'is_superuser',
        )

    def clean_email(self) -> str:
        email = User.objects.normalize_email(self.cleaned_data.get('email', '')).strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('A user with this email address already exists.')
        return email


class CustomUserAdminChangeForm(UserChangeForm):
    """Safe admin edit form preserving hashed passwords and normalized email."""

    class Meta:
        model = User
        fields = '__all__'

    def clean_email(self) -> str:
        email = User.objects.normalize_email(self.cleaned_data.get('email', '')).strip().lower()
        qs = User.objects.filter(email__iexact=email)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('Another user with this email address already exists.')
        return email


@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    """Admin interface for managing BusTripAlert users, roles, and privileges."""

    add_form = CustomUserAdminCreationForm
    form = CustomUserAdminChangeForm
    model = User

    list_display = (
        'id',
        'name',
        'email',
        'role',
        'is_active',
        'is_staff',
        'date_joined',
    )
    list_display_links = ('id', 'name', 'email')
    list_filter = ('role', 'is_active', 'is_staff', 'is_superuser')
    search_fields = ('name', 'email', 'phone_number')
    ordering = ('-date_joined',)
    readonly_fields = ('date_joined', 'last_login')

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal Information', {'fields': ('name', 'phone_number')}),
        (
            'Role & Permissions',
            {
                'fields': (
                    'role',
                    'is_active',
                    'is_staff',
                    'is_superuser',
                    'groups',
                    'user_permissions',
                )
            },
        ),
        ('Audit Dates', {'fields': ('last_login', 'date_joined')}),
    )

    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': (
                    'email',
                    'name',
                    'phone_number',
                    'role',
                    'password1',
                    'password2',
                    'is_active',
                    'is_staff',
                    'is_superuser',
                ),
            },
        ),
    )


admin.site.site_header = 'BusTripAlert Administration'
admin.site.site_title = 'BusTripAlert Admin Portal'
admin.site.index_title = 'Platform Architecture & User Management'
