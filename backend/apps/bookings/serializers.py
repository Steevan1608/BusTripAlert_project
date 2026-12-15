from rest_framework import serializers

from apps.bookings.models import JourneyRequest


class JourneyRequestSerializer(serializers.ModelSerializer):
    pickup_name = serializers.CharField(source='pickup_stop.name', read_only=True)
    pickup_code = serializers.CharField(source='pickup_stop.code', read_only=True)
    pickup_city = serializers.CharField(source='pickup_stop.city.name', read_only=True)
    destination_name = serializers.CharField(source='destination_stop.name', read_only=True)
    destination_code = serializers.CharField(source='destination_stop.code', read_only=True)
    destination_city = serializers.CharField(source='destination_stop.city.name', read_only=True)

    class Meta:
        model = JourneyRequest
        fields = (
            'id',
            'pickup_stop',
            'pickup_name',
            'pickup_code',
            'pickup_city',
            'destination_stop',
            'destination_name',
            'destination_code',
            'destination_city',
            'is_demo',
            'status',
            'created_at',
        )
        read_only_fields = ('id', 'is_demo', 'status', 'created_at')
