"""Protected internal demo views for BusTripAlert."""

from django.shortcuts import render
from django.views.decorators.cache import never_cache

from apps.accounts.permissions import demo_required


@never_cache
@demo_required
def demo_dashboard_view(request):
    """Protected internal Demo workspace view for DEMO and ADMIN users."""
    return render(request, 'dashboards/demo_dashboard.html')
