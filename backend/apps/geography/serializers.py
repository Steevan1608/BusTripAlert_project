from rest_framework import serializers

from apps.geography.models import BusStop, City, Country, District, Locality, State


class GeographySerializer(serializers.ModelSerializer):
    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('This field may not be blank.')
        return cleaned

    def validate(self, attrs):
        instance = self.instance
        latitude = attrs.get('latitude', getattr(instance, 'latitude', None))
        longitude = attrs.get('longitude', getattr(instance, 'longitude', None))
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError(
                {'latitude': 'Latitude and longitude must be supplied together.'}
            )
        name = attrs.get('name')
        model = self.Meta.model
        if name:
            filters = {'name__iexact': name.strip()}
            for field_name in ('state', 'district', 'city', 'kind'):
                field = model._meta.get_field(field_name) if any(
                    field.name == field_name for field in model._meta.fields
                ) else None
                if field is None:
                    continue
                value = attrs.get(field_name, getattr(instance, field_name, None))
                if value is None and field.has_default():
                    value = field.get_default()
                if value is not None:
                    filters[field_name] = value
            duplicates = model.objects.filter(**filters)
            if instance is not None:
                duplicates = duplicates.exclude(pk=instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError(
                    {'name': 'A matching geography record already exists.'}
                )
        if model is State and attrs.get('code'):
            duplicates = State.objects.filter(code__iexact=attrs['code'].strip())
            if instance is not None:
                duplicates = duplicates.exclude(pk=instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError(
                    {'code': 'A state with this code already exists.'}
                )
        if model is BusStop and attrs.get('code'):
            city = attrs.get('city', getattr(instance, 'city', None))
            if city is not None:
                duplicates = BusStop.objects.filter(
                    city=city,
                    code__iexact=attrs['code'].strip(),
                )
                if instance is not None:
                    duplicates = duplicates.exclude(pk=instance.pk)
                if duplicates.exists():
                    raise serializers.ValidationError(
                        {'code': 'A bus stop with this code already exists in this city.'}
                    )
        return attrs

    def update(self, instance, validated_data):
        identity_fields = (
            'name', 'code', 'state', 'district', 'city', 'kind',
            'provenance', 'source_type',
        )
        coordinate_fields = ('latitude', 'longitude')
        identity_changed = any(
            field in validated_data and validated_data[field] != getattr(instance, field)
            for field in identity_fields
        )
        coordinates_changed = any(
            field in validated_data and validated_data[field] != getattr(instance, field)
            for field in coordinate_fields
        )
        instance = super().update(instance, validated_data)
        if identity_changed or coordinates_changed:
            instance.is_verified = False
            instance.verified_by = None
            instance.verified_at = None
            instance.provenance_name = ''
            instance.verification_notes = ''
        if coordinates_changed:
            instance.gps_provenance = ''
            instance.gps_source_name = ''
        if identity_changed or coordinates_changed:
            instance.save()
        return instance


class CountrySerializer(GeographySerializer):
    class Meta:
        model = Country
        fields = (
            'id', 'name', 'code', 'is_verified', 'verification_status', 'is_active',
            'source_type', 'provenance', 'provenance_name', 'verification_notes',
            'verified_by', 'verified_at',
        )
        read_only_fields = (
            'is_verified', 'provenance_name', 'verification_notes',
            'verified_by', 'verified_at',
        )

    def validate_code(self, value):
        return value.strip().upper()


class StateSerializer(GeographySerializer):
    country_name = serializers.CharField(source='country.name', read_only=True, allow_null=True)

    class Meta:
        model = State
        fields = (
            'id', 'country', 'country_name', 'name', 'code', 'is_verified',
            'verification_status', 'is_active', 'source_type', 'provenance',
            'provenance_name', 'verification_notes', 'verified_by', 'verified_at',
        )
        read_only_fields = (
            'is_verified', 'provenance_name', 'verification_notes',
            'verified_by', 'verified_at',
        )

    def validate_code(self, value):
        return value.strip().upper()


class DistrictSerializer(GeographySerializer):
    state_name = serializers.CharField(source='state.name', read_only=True)

    class Meta:
        model = District
        fields = (
            'id', 'state', 'state_name', 'name', 'is_verified',
            'verification_status', 'is_active', 'source_type',
            'provenance', 'provenance_name', 'verification_notes',
            'verified_by', 'verified_at',
        )
        read_only_fields = (
            'is_verified', 'provenance_name', 'verification_notes',
            'verified_by', 'verified_at',
        )


class CitySerializer(GeographySerializer):
    district_name = serializers.CharField(source='district.name', read_only=True)
    state_name = serializers.CharField(source='district.state.name', read_only=True)

    class Meta:
        model = City
        fields = (
            'id', 'district', 'district_name', 'state_name', 'name', 'kind',
            'latitude', 'longitude', 'is_verified', 'verification_status',
            'is_active', 'source_type', 'provenance',
            'provenance_name', 'verification_notes', 'gps_provenance',
            'gps_source_name', 'verified_by', 'verified_at',
        )
        read_only_fields = (
            'is_verified', 'provenance_name', 'verification_notes',
            'gps_provenance', 'gps_source_name', 'verified_by', 'verified_at',
        )


class LocalitySerializer(GeographySerializer):
    city_name = serializers.CharField(source='city.name', read_only=True)

    class Meta:
        model = Locality
        fields = (
            'id', 'city', 'city_name', 'name', 'kind', 'latitude',
            'longitude', 'is_verified', 'verification_status', 'is_active',
            'source_type', 'provenance',
            'provenance_name', 'verification_notes', 'gps_provenance',
            'gps_source_name', 'verified_by', 'verified_at',
        )
        read_only_fields = (
            'is_verified', 'provenance_name', 'verification_notes',
            'gps_provenance', 'gps_source_name', 'verified_by', 'verified_at',
        )

    def validate(self, attrs):
        return super().validate(attrs)


class BusStopSerializer(GeographySerializer):
    city_name = serializers.CharField(source='city.name', read_only=True)
    locality_name = serializers.CharField(source='locality.name', read_only=True, allow_null=True)
    district_name = serializers.CharField(source='city.district.name', read_only=True)
    state_name = serializers.CharField(source='city.district.state.name', read_only=True)
    country_name = serializers.SerializerMethodField()

    def get_country_name(self, obj):
        country = obj.city.district.state.country
        return country.name if country else ''

    class Meta:
        model = BusStop
        fields = (
            'id', 'city', 'city_name', 'district_name', 'state_name',
            'country_name', 'locality', 'locality_name', 'name',
            'code', 'latitude', 'longitude', 'is_pickup', 'is_approved_pickup',
            'is_verified', 'verification_status', 'is_active', 'source_type',
            'provenance', 'gps_provenance',
            'provenance_name', 'verification_notes', 'gps_source_name',
            'verified_by', 'verified_at',
        )
        read_only_fields = (
            'is_verified', 'is_approved_pickup', 'provenance_name',
            'verification_notes', 'gps_provenance', 'gps_source_name',
            'verified_by', 'verified_at',
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        city = attrs.get('city', getattr(self.instance, 'city', None))
        locality = attrs.get('locality', getattr(self.instance, 'locality', None))
        if locality and city and locality.city_id != city.id:
            raise serializers.ValidationError(
                {'locality': 'The locality must belong to the selected city.'}
            )
        if attrs.get('is_approved_pickup') and not attrs.get(
            'is_pickup',
            getattr(self.instance, 'is_pickup', False),
        ):
            raise serializers.ValidationError(
                {'is_approved_pickup': 'Approved pickup points must be marked as pickups.'}
            )
        return attrs

    def validate_code(self, value):
        return value.strip()

