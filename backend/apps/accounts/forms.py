"""Authentication, password management, and user profile forms for BusTripAlert."""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from apps.accounts.models import User, phone_number_validator


class BootstrapFormMixin:
    """Apply consistent Bootstrap 5 form styling to form fields."""

    def _apply_bootstrap_classes(self) -> None:
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                existing = widget.attrs.get('class', '')
                widget.attrs['class'] = f'{existing} form-check-input'.strip()
            elif isinstance(widget, forms.Select):
                existing = widget.attrs.get('class', '')
                widget.attrs['class'] = f'{existing} form-select'.strip()
            else:
                existing = widget.attrs.get('class', '')
                widget.attrs['class'] = f'{existing} form-control'.strip()


class PassengerRegistrationForm(BootstrapFormMixin, forms.ModelForm):
    """Public self-registration form creating PASSENGER accounts only."""

    name = forms.CharField(
        max_length=150,
        min_length=2,
        label='Full Name',
        widget=forms.TextInput(
            attrs={
                'placeholder': 'Enter your full name',
                'autocomplete': 'name',
            }
        ),
    )
    email = forms.EmailField(
        max_length=254,
        label='Email Address',
        widget=forms.EmailInput(
            attrs={
                'placeholder': 'you@example.com',
                'autocomplete': 'email',
            }
        ),
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        label='Phone Number (Optional)',
        widget=forms.TextInput(
            attrs={
                'placeholder': '+91 9876543210',
                'autocomplete': 'tel',
            }
        ),
    )
    password = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                'placeholder': 'Create a strong password',
                'autocomplete': 'new-password',
                'data-password-strength-input': 'true',
            }
        ),
    )
    confirm_password = forms.CharField(
        label='Confirm Password',
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                'placeholder': 'Re-enter your password',
                'autocomplete': 'new-password',
                'data-confirm-password-input': 'true',
            }
        ),
    )

    class Meta:
        model = User
        fields = ('name', 'email', 'phone_number')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()

    def clean_name(self) -> str:
        """Trim and validate full name."""
        name = (self.cleaned_data.get('name') or '').strip()
        if len(name) < 2:
            raise ValidationError('Please enter your full name (at least 2 characters).')
        return name

    def clean_email(self) -> str:
        """Normalize email and reject duplicate accounts."""
        email = User.objects.normalize_email(self.cleaned_data.get('email', '')).strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email address already exists.')
        return email

    def clean_phone_number(self) -> str:
        """Validate optional phone number format when provided."""
        phone = (self.cleaned_data.get('phone_number') or '').strip()
        if phone:
            phone_number_validator(phone)
        return phone

    def clean(self):
        """Verify password confirmation and Django password validators."""
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', 'Passwords do not match.')

        if password:
            candidate = User(
                name=cleaned_data.get('name', ''),
                email=cleaned_data.get('email', ''),
                phone_number=cleaned_data.get('phone_number', ''),
            )
            try:
                validate_password(password, user=candidate)
            except ValidationError as exc:
                self.add_error('password', exc)

        return cleaned_data

    def save(self, commit: bool = True) -> User:
        """Persist a new PASSENGER user with a securely hashed password."""
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.name = self.cleaned_data['name']
        user.phone_number = self.cleaned_data.get('phone_number', '')
        # Enforce strict privilege boundary: public signup ALWAYS creates PASSENGER
        user.role = User.Role.PASSENGER
        user.is_active = True
        user.is_staff = False
        user.is_superuser = False
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class EmailAuthenticationForm(BootstrapFormMixin, forms.Form):
    """Session login form authenticating users by email and password."""

    email = forms.EmailField(
        max_length=254,
        label='Email Address',
        widget=forms.EmailInput(
            attrs={
                'placeholder': 'Enter your registered email',
                'autocomplete': 'email',
                'autofocus': True,
            }
        ),
    )
    password = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                'placeholder': 'Enter your password',
                'autocomplete': 'current-password',
            }
        ),
    )
    remember_me = forms.BooleanField(
        required=False,
        initial=False,
        label='Keep me signed in',
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()

    def clean(self):
        """Authenticate email credentials and verify account active state."""
        cleaned_data = super().clean()
        raw_email = cleaned_data.get('email')
        password = cleaned_data.get('password')

        if raw_email and password:
            email = User.objects.normalize_email(raw_email).strip().lower()
            cleaned_data['email'] = email

            matched_user = User.objects.filter(email__iexact=email).first()
            if matched_user is None or not matched_user.check_password(password):
                raise ValidationError(
                    'Invalid email address or password.',
                    code='invalid_login',
                )

            if not matched_user.is_active:
                raise ValidationError(
                    'This account is inactive. Please contact an administrator.',
                    code='inactive',
                )

            authenticated_user = authenticate(
                self.request,
                username=matched_user.email,
                password=password,
            )
            if authenticated_user is None:
                raise ValidationError(
                    'Unable to sign in with the provided credentials.',
                    code='invalid_login',
                )
            self.user_cache = authenticated_user

        return cleaned_data

    def get_user(self):
        """Return the authenticated User instance when validation succeeds."""
        return self.user_cache


class CustomPasswordResetForm(BootstrapFormMixin, PasswordResetForm):
    """Forgot-password form with Bootstrap 5 styling."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].label = 'Registered Email Address'
        self.fields['email'].widget.attrs.update({'placeholder': 'Enter your account email'})
        self._apply_bootstrap_classes()

    def clean_email(self) -> str:
        """Normalize input email cleanly."""
        return User.objects.normalize_email(self.cleaned_data.get('email', '')).strip().lower()


class CustomSetPasswordForm(BootstrapFormMixin, SetPasswordForm):
    """Password reset confirmation form enforcing Django password validators."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['new_password1'].label = 'New Password'
        self.fields['new_password1'].widget.attrs.update(
            {
                'placeholder': 'Enter new password',
                'data-password-strength-input': 'true',
            }
        )
        self.fields['new_password2'].label = 'Confirm New Password'
        self.fields['new_password2'].widget.attrs.update(
            {
                'placeholder': 'Confirm new password',
                'data-confirm-password-input': 'true',
            }
        )
        self._apply_bootstrap_classes()


class CustomPasswordChangeForm(BootstrapFormMixin, PasswordChangeForm):
    """Authenticated password change form verifying current password."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].label = 'Current Password'
        self.fields['old_password'].widget.attrs.update({'placeholder': 'Enter current password'})
        self.fields['new_password1'].label = 'New Password'
        self.fields['new_password1'].widget.attrs.update(
            {
                'placeholder': 'Enter new password',
                'data-password-strength-input': 'true',
            }
        )
        self.fields['new_password2'].label = 'Confirm New Password'
        self.fields['new_password2'].widget.attrs.update(
            {
                'placeholder': 'Confirm new password',
                'data-confirm-password-input': 'true',
            }
        )
        self._apply_bootstrap_classes()


class ProfileUpdateForm(BootstrapFormMixin, forms.ModelForm):
    """Profile management form allowing updates strictly to name and phone_number."""

    name = forms.CharField(
        max_length=150,
        min_length=2,
        label='Full Name',
        widget=forms.TextInput(attrs={'placeholder': 'Your full name'}),
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        label='Phone Number',
        widget=forms.TextInput(attrs={'placeholder': '+91 9876543210'}),
    )

    class Meta:
        model = User
        fields = ('name', 'phone_number')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()

    def clean_name(self) -> str:
        name = (self.cleaned_data.get('name') or '').strip()
        if len(name) < 2:
            raise ValidationError('Full name must be at least 2 characters.')
        return name

    def clean_phone_number(self) -> str:
        phone = (self.cleaned_data.get('phone_number') or '').strip()
        if phone:
            phone_number_validator(phone)
        return phone


class AdminUserCreationForm(BootstrapFormMixin, forms.ModelForm):
    """Trusted administrator form for creating Passenger, Operator, or Admin accounts."""

    name = forms.CharField(
        max_length=150,
        min_length=2,
        label='Full Name',
        widget=forms.TextInput(attrs={'placeholder': 'User full name'}),
    )
    email = forms.EmailField(
        max_length=254,
        label='Email Address',
        widget=forms.EmailInput(attrs={'placeholder': 'user@example.com'}),
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        label='Phone Number (Optional)',
        widget=forms.TextInput(attrs={'placeholder': '+91 9876543210'}),
    )
    password = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                'placeholder': 'Create temporary or initial password',
                'data-password-strength-input': 'true',
            }
        ),
    )
    confirm_password = forms.CharField(
        label='Confirm Password',
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                'placeholder': 'Confirm password',
                'data-confirm-password-input': 'true',
            }
        ),
    )

    class Meta:
        model = User
        fields = ('name', 'email', 'phone_number', 'role', 'is_active')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()

    def clean_name(self) -> str:
        name = (self.cleaned_data.get('name') or '').strip()
        if len(name) < 2:
            raise ValidationError('Full name must be at least 2 characters.')
        return name

    def clean_email(self) -> str:
        email = User.objects.normalize_email(self.cleaned_data.get('email', '')).strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('A user with this email address already exists.')
        return email

    def clean_phone_number(self) -> str:
        phone = (self.cleaned_data.get('phone_number') or '').strip()
        if phone:
            phone_number_validator(phone)
        return phone

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')
        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', 'Passwords do not match.')
        if password:
            candidate = User(
                name=cleaned_data.get('name', ''),
                email=cleaned_data.get('email', ''),
                phone_number=cleaned_data.get('phone_number', ''),
                role=cleaned_data.get('role', User.Role.PASSENGER),
            )
            try:
                validate_password(password, user=candidate)
            except ValidationError as exc:
                self.add_error('password', exc)
        return cleaned_data

    def save(self, commit: bool = True) -> User:
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.name = self.cleaned_data['name']
        user.phone_number = self.cleaned_data.get('phone_number', '')
        user.set_password(self.cleaned_data['password'])
        # Only ADMIN accounts created by an admin receive Django staff status
        user.is_staff = user.role == User.Role.ADMIN
        user.is_superuser = False
        if commit:
            user.save()
        return user
