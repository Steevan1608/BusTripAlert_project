from django.contrib import admin

from apps.geography.models import BusStop, City, Country, District, Locality, State


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'is_verified', 'is_active')
    list_filter = ('is_verified', 'is_active')
    search_fields = ('name', 'code')


@admin.register(State)
class StateAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'is_verified', 'is_active')
    list_filter = ('is_verified', 'is_active')
    search_fields = ('name', 'code')


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ('name', 'state', 'is_verified', 'is_active')
    list_filter = ('state', 'is_verified', 'is_active')
    search_fields = ('name',)


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ('name', 'kind', 'district', 'is_verified', 'is_active')
    list_filter = ('kind', 'is_verified', 'is_active')
    search_fields = ('name',)


@admin.register(Locality)
class LocalityAdmin(admin.ModelAdmin):
    list_display = ('name', 'kind', 'city', 'is_verified', 'is_active')
    list_filter = ('kind', 'is_verified', 'is_active')
    search_fields = ('name', 'city__name')


@admin.register(BusStop)
class BusStopAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'city',
        'is_pickup',
        'is_approved_pickup',
        'is_verified',
        'is_active',
    )
    list_filter = ('is_pickup', 'is_approved_pickup', 'is_verified', 'is_active')
    search_fields = ('name', 'code', 'city__name')
