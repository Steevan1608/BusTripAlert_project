from django.contrib import admin

from apps.routes.models import Route, RouteStop, TripSchedule


class RouteStopInline(admin.TabularInline):
    model = RouteStop
    extra = 0


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = (
        'unique_identifier',
        'name',
        'origin',
        'destination',
        'approval_status',
        'verification_status',
        'is_active',
    )
    list_filter = ('approval_status', 'verification_status', 'is_active')
    search_fields = (
        'unique_identifier',
        'name',
        'origin',
        'destination',
        'operator__company_name',
    )
    inlines = (RouteStopInline,)


@admin.register(RouteStop)
class RouteStopAdmin(admin.ModelAdmin):
    list_display = ('route', 'sequence', 'name', 'is_boarding_point', 'is_active')
    list_filter = ('is_boarding_point', 'is_active')
    search_fields = ('name', 'route__name')


@admin.register(TripSchedule)
class TripScheduleAdmin(admin.ModelAdmin):
    list_display = ('route', 'bus', 'departure_at', 'arrival_at', 'fare', 'status')
    list_filter = ('status',)
