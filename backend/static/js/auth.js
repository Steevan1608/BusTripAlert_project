// Authentication UX helpers (password visibility toggles, strength meter, match validation)

document.addEventListener('DOMContentLoaded', () => {
    // Password visibility toggle buttons
    document.querySelectorAll('[data-toggle-password]').forEach((btn) => {
        btn.addEventListener('click', () => {
            const targetId = btn.getAttribute('data-toggle-password');
            const input = document.getElementById(targetId);
            if (!input) return;

            const icon = btn.querySelector('i');
            if (input.type === 'password') {
                input.type = 'text';
                if (icon) {
                    icon.classList.remove('bi-eye');
                    icon.classList.add('bi-eye-slash');
                }
                btn.setAttribute('aria-label', 'Hide password');
            } else {
                input.type = 'password';
                if (icon) {
                    icon.classList.remove('bi-eye-slash');
                    icon.classList.add('bi-eye');
                }
                btn.setAttribute('aria-label', 'Show password');
            }
        });
    });

    // Live password strength indicator on registration / reset / change-password forms
    const passwordInput = document.querySelector('[data-password-strength-input="true"]');
    const meterBar = document.getElementById('passwordStrengthBar');
    const meterLabel = document.getElementById('passwordStrengthLabel');

    if (passwordInput && meterBar && meterLabel) {
        passwordInput.addEventListener('input', () => {
            const val = passwordInput.value || '';
            let score = 0;
            if (val.length >= 8) score += 1;
            if (/[A-Z]/.test(val) && /[a-z]/.test(val)) score += 1;
            if (/\d/.test(val)) score += 1;
            if (/[^A-Za-z0-9]/.test(val)) score += 1;

            const states = [
                { width: '0%', color: '#e2e8f0', text: 'Enter at least 8 characters' },
                { width: '25%', color: '#dc2626', text: 'Weak password' },
                { width: '50%', color: '#f97316', text: 'Fair password' },
                { width: '75%', color: '#0284c7', text: 'Good password' },
                { width: '100%', color: '#16a34a', text: 'Strong password' },
            ];
            const state = val.length === 0 ? states[0] : states[Math.max(1, score)];
            meterBar.style.width = state.width;
            meterBar.style.backgroundColor = state.color;
            meterLabel.textContent = state.text;
        });
    }

    // Confirm password live match hint
    const confirmInput = document.querySelector('[data-confirm-password-input="true"]');
    const matchHint = document.getElementById('confirmPasswordHint');
    if (passwordInput && confirmInput && matchHint) {
        const updateMatch = () => {
            if (!confirmInput.value) {
                matchHint.textContent = '';
                matchHint.className = 'form-text';
                return;
            }
            if (passwordInput.value === confirmInput.value) {
                matchHint.textContent = 'Passwords match.';
                matchHint.className = 'form-text text-success';
            } else {
                matchHint.textContent = 'Passwords do not match yet.';
                matchHint.className = 'form-text text-danger';
            }
        };
        passwordInput.addEventListener('input', updateMatch);
        confirmInput.addEventListener('input', updateMatch);
    }
});
