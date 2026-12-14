"""Cache-backed login rate limiting utilities for BusTripAlert."""

from django.conf import settings
from django.core.cache import cache


def _get_client_ip(request) -> str:
    """Return the client IP address from REMOTE_ADDR safely."""
    return (request.META.get('REMOTE_ADDR') or 'unknown').strip()


def _rate_limit_keys(request, email: str) -> tuple[str, str]:
    """Build cache keys scoped by client IP and (IP + email)."""
    client_ip = _get_client_ip(request)
    normalized_email = (email or '').strip().lower()
    ip_email_key = f'login_rl:ip_email:{client_ip}:{normalized_email}'
    ip_only_key = f'login_rl:ip:{client_ip}'
    return ip_email_key, ip_only_key


def is_login_rate_limited(request, email: str) -> tuple[bool, int]:
    """Return (is_limited, window_seconds) if failed login threshold was exceeded."""
    max_attempts = getattr(settings, 'LOGIN_RATE_LIMIT_MAX_ATTEMPTS', 5)
    window_seconds = getattr(settings, 'LOGIN_RATE_LIMIT_WINDOW_SECONDS', 300)
    if max_attempts <= 0:
        return False, 0

    ip_email_key, ip_only_key = _rate_limit_keys(request, email)
    email_attempts = cache.get(ip_email_key, 0)
    ip_attempts = cache.get(ip_only_key, 0)

    # Allow slightly higher per-IP ceiling to support shared NAT networks while blocking brute force
    if email_attempts >= max_attempts or ip_attempts >= (max_attempts * 3):
        return True, window_seconds
    return False, 0


def record_failed_login(request, email: str) -> None:
    """Increment failed login counters for IP and IP+email pairs."""
    window_seconds = getattr(settings, 'LOGIN_RATE_LIMIT_WINDOW_SECONDS', 300)
    ip_email_key, ip_only_key = _rate_limit_keys(request, email)

    for key in (ip_email_key, ip_only_key):
        current = cache.get(key)
        if current is None:
            cache.set(key, 1, timeout=window_seconds)
        else:
            try:
                cache.incr(key)
            except ValueError:
                cache.set(key, int(current) + 1, timeout=window_seconds)


def clear_failed_logins(request, email: str) -> None:
    """Reset the IP+email rate-limit counter after a successful authentication."""
    ip_email_key, _ = _rate_limit_keys(request, email)
    cache.delete(ip_email_key)
