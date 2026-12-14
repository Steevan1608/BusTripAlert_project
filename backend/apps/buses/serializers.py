from rest_framework import serializers

from apps.buses.models import Bus


class BusSerializer(serializers.ModelSerializer):
    operator_id = serializers.IntegerField(source='operator.id', read_only=True)
    operator_name = serializers.CharField(source='operator.company_name', read_only=True)

    class Meta:
        model = Bus
        fields = (
            'id',
            'operator_id',
            'operator_name',
            'registration_number',
            'name',
            'bus_type',
            'total_seats',
            'seat_layout',
            'status',
            'amenities',
            'is_active',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'operator_id',
            'operator_name',
            'created_at',
            'updated_at',
        )

    def validate_registration_number(self, value):
        cleaned = value.strip().upper()
        qs = Bus.objects.filter(registration_number__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A bus with this registration number already exists.')
        return cleaned

    def validate_seat_layout(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError('Seat layout must be a JSON object.')
        return value

    def validate_amenities(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError('Amenities must be a JSON list.')
        return value
