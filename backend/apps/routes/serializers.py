from django.utils import timezone
from rest_framework import serializers

from apps.routes.models import Route, RouteStop, TripSchedule


class RouteStopSerializer(serializers.ModelSerializer):
    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            fields['sequence'].read_only = True
        return fields

    class Meta:
        model = RouteStop
        fields = (
            'id',
            'route',
            'geography_stop',
            'name',
            'sequence',
            'latitude',
            'longitude',
            'gps_status',
            'gps_provenance',
            'gps_source_name',
            'is_verified',
            'verified_by',
            'verified_at',
            'verification_status',
            'provenance',
            'provenance_name',
            'verification_notes',
            'is_boarding_point',
            'estimated_arrival_offset_minutes',
            'is_active',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id', 'route', 'created_at', 'updated_at',
            'name', 'latitude', 'longitude', 'gps_status', 'gps_provenance',
            'gps_source_name',
            'is_verified', 'verified_by', 'verified_at', 'verification_status',
            'provenance', 'provenance_name', 'verification_notes',
        )

    def validate(self, attrs):
        geography_stop = attrs.get(
            'geography_stop',
            getattr(self.instance, 'geography_stop', None),
        )
        latitude = attrs.get('latitude', getattr(self.instance, 'latitude', None))
        longitude = attrs.get('longitude', getattr(self.instance, 'longitude', None))
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError({'latitude': 'Latitude and longitude must be supplied together.'})
        if self.instance is None and geography_stop is None:
            raise serializers.ValidationError(
                {'geography_stop': 'Select an existing geography master bus stop.'}
            )
        route = self.context.get('route')
        if geography_stop and not geography_stop.has_verified_geography:
            raise serializers.ValidationError(
                {'geography_stop': 'Select an active, admin-verified geography stop.'}
            )
        if route and geography_stop and RouteStop.objects.filter(
            route=route,
            geography_stop=geography_stop,
            is_active=True,
        ).exclude(pk=getattr(self.instance, 'pk', None)).exists():
            raise serializers.ValidationError(
                {'geography_stop': 'This geography stop is already on the route.'}
            )
        return attrs

    def create(self, validated_data):
        geography_stop = validated_data['geography_stop']
        validated_data.update({
            'name': geography_stop.name,
            'latitude': geography_stop.latitude,
            'longitude': geography_stop.longitude,
            'provenance': geography_stop.provenance,
            'is_verified': False,
            'verified_by': None,
            'verified_at': None,
            'gps_status': 'UNKNOWN',
            'gps_provenance': '',
            'gps_source_name': '',
            'verification_status': 'UNVERIFIED',
            'provenance_name': '',
            'verification_notes': '',
        })
        return super().create(validated_data)

    def update(self, instance, validated_data):
        geography_stop = validated_data.get('geography_stop')
        if geography_stop and geography_stop.pk != instance.geography_stop_id:
            validated_data.update({
                'name': geography_stop.name,
                'latitude': geography_stop.latitude,
                'longitude': geography_stop.longitude,
                'provenance': geography_stop.provenance,
                'is_verified': False,
                'verified_by': None,
                'verified_at': None,
                'gps_status': 'UNKNOWN',
                'gps_provenance': '',
                'gps_source_name': '',
                'verification_status': 'UNVERIFIED',
                'provenance': '',
                'provenance_name': '',
                'verification_notes': '',
            })
        return super().update(instance, validated_data)

    def validate_sequence(self, value):
        if value < 1:
            raise serializers.ValidationError('Stop sequence must start at 1.')
        return value


class RouteSerializer(serializers.ModelSerializer):
    operator_id = serializers.IntegerField(source='operator.id', read_only=True)
    stops = serializers.SerializerMethodField()
    eligibility = serializers.SerializerMethodField()

    class Meta:
        model = Route
        fields = (
            'id',
            'operator_id',
            'unique_identifier',
            'name',
            'origin',
            'destination',
            'distance_km',
            'estimated_duration_minutes',
            'approval_status',
            'verification_status',
            'provenance',
            'provenance_name',
            'verification_notes',
            'rejection_reason',
            'rejected_by',
            'rejected_at',
            'geometry',
            'geometry_provenance',
            'geometry_source_name',
            'geometry_verified_by',
            'geometry_verified_at',
            'verified_by',
            'verified_at',
            'is_active',
            'stops',
            'eligibility',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id', 'operator_id', 'unique_identifier', 'approval_status',
            'verification_status', 'provenance', 'geometry', 'stops',
            'provenance_name', 'verification_notes',
            'geometry_provenance', 'geometry_source_name',
            'geometry_verified_by', 'geometry_verified_at',
            'verified_by', 'verified_at', 'eligibility', 'created_at', 'updated_at',
            'rejection_reason', 'rejected_by', 'rejected_at',
        )

    def get_eligibility(self, obj):
        return obj.eligibility()

    def get_stops(self, obj):
        return RouteStopSerializer(obj.ordered_stops, many=True).data

    def validate_name(self, value):
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Route name must be at least 2 characters.')
        return cleaned

    def update(self, instance, validated_data):
        route_fields = (
            'name',
            'origin',
            'destination',
            'distance_km',
            'estimated_duration_minutes',
        )
        changed = any(
            field in validated_data and validated_data[field] != getattr(instance, field)
            for field in route_fields
        )
        instance = super().update(instance, validated_data)
        if changed:
            instance.approval_status = Route.ApprovalStatus.DRAFT
            instance.verification_status = 'UNVERIFIED'
            instance.verified_by = None
            instance.verified_at = None
            instance.provenance = ''
            instance.provenance_name = ''
            instance.verification_notes = ''
            instance.geometry = {}
            instance.geometry_provenance = ''
            instance.geometry_source_name = ''
            instance.geometry_verified_by = None
            instance.geometry_verified_at = None
            instance.save(update_fields=[
                'approval_status',
                'verification_status',
                'verified_by',
                'verified_at',
                'provenance',
                'provenance_name',
                'verification_notes',
                'geometry',
                'geometry_provenance',
                'geometry_source_name',
                'geometry_verified_by',
                'geometry_verified_at',
                'updated_at',
            ])
        return instance


class TripScheduleSerializer(serializers.ModelSerializer):
    route_name = serializers.CharField(source='route.name', read_only=True)
    bus_name = serializers.CharField(source='bus.name', read_only=True)

    class Meta:
        model = TripSchedule
        fields = (
            'id',
            'operator',
            'route',
            'bus',
            'route_name',
            'bus_name',
            'departure_at',
            'arrival_at',
            'fare',
            'status',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'operator', 'route_name', 'bus_name', 'created_at', 'updated_at')

    def validate(self, attrs):
        departure = attrs.get('departure_at', getattr(self.instance, 'departure_at', None))
        arrival = attrs.get('arrival_at', getattr(self.instance, 'arrival_at', None))
        route = attrs.get('route', getattr(self.instance, 'route', None))
        bus = attrs.get('bus', getattr(self.instance, 'bus', None))
        if not departure or not arrival:
            raise serializers.ValidationError({'departure_at': 'Departure and arrival times are required.'})
        if arrival <= departure:
            raise serializers.ValidationError({'arrival_at': 'Arrival must be later than departure.'})
        if departure <= timezone.now():
            raise serializers.ValidationError({'departure_at': 'Departure must be in the future.'})
        if route and bus and route.operator_id != bus.operator_id:
            raise serializers.ValidationError({'bus': 'Bus must belong to the route operator.'})
        if getattr(self, 'context', {}).get('operator') and route:
            operator = self.context['operator']
            if route.operator_id != operator.id:
                raise serializers.ValidationError({'route': 'Route must belong to your operator account.'})
            if bus and bus.operator_id != operator.id:
                raise serializers.ValidationError({'bus': 'Bus must belong to your operator account.'})
        return attrs
