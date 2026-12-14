from django.contrib import admin

from apps.buses.models import Bus


@admin.register(Bus)
class BusAdmin(admin.ModelAdmin):
    list_display = ('registration_number', 'name', 'operator', 'bus_type', 'total_seats', 'status', 'is_active')
    list_filter = ('bus_type', 'status', 'is_active')
    search_fields = ('registration_number', 'name', 'operator__company_name')
