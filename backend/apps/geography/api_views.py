from django.db.models import F, Q
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.core.validators import URLValidator
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.api_views import api_error, api_success
from apps.accounts.permissions import IsAdminRole
from apps.geography.models import BusStop, City, Country, District, Locality, State
from apps.geography.serializers import (
    BusStopSerializer,
    CitySerializer,
    CountrySerializer,
    DistrictSerializer,
    LocalitySerializer,
    StateSerializer,
)


def _http_source(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 300:
        return None
    source = value.strip()
    try:
        URLValidator(schemes=['http', 'https'])(source)
    except DjangoValidationError:
        return None
    return source


def _required_text(value, max_length):
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        return None
    return value.strip()


def _verified_parent_records(obj):
    if isinstance(obj, District):
        return [obj.state]
    if isinstance(obj, City):
        return [obj.district, obj.district.state]
    if isinstance(obj, Locality):
        return [obj.city, obj.city.district, obj.city.district.state]
    if isinstance(obj, BusStop):
        records = [obj.city, obj.city.district, obj.city.district.state]
        if obj.locality_id:
            records.append(obj.locality)
        return records
    return []


def _has_verified_record_evidence(record):
    if not (
        record.is_active
        and record.is_verified
        and record.verified_by_id is not None
        and record.provenance.strip()
        and record.provenance_name.strip()
        and record.verification_notes.strip()
    ):
        return False
    if not hasattr(record, 'latitude'):
        return True
    if (record.latitude is None) != (record.longitude is None):
        return False
    return (
        record.latitude is None
        or bool(record.gps_provenance.strip() and record.gps_source_name.strip())
    )


def _verified_geo_queryset(queryset, model):
    queryset = queryset.filter(
        is_active=True,
        is_verified=True,
        verified_by__isnull=False,
    ).exclude(provenance='').exclude(provenance_name='').exclude(verification_notes='')
    parent_paths = {
        District: ('state',),
        City: ('district', 'district__state'),
        Locality: ('city', 'city__district', 'city__district__state'),
        BusStop: ('city', 'city__district', 'city__district__state'),
    }
    for path in parent_paths.get(model, ()):
        queryset = queryset.filter(
            **{
                f'{path}__is_active': True,
                f'{path}__is_verified': True,
                f'{path}__verified_by__isnull': False,
                f'{path}__provenance_name__gt': '',
                f'{path}__verification_notes__gt': '',
            },
        ).exclude(**{f'{path}__provenance': ''})
        if path.split('__')[-1] in ('city', 'locality'):
            queryset = queryset.filter(
                Q(**{
                    f'{path}__latitude__isnull': True,
                    f'{path}__longitude__isnull': True,
                })
                | Q(**{
                    f'{path}__latitude__isnull': False,
                    f'{path}__longitude__isnull': False,
                    f'{path}__gps_provenance__gt': '',
                    f'{path}__gps_source_name__gt': '',
                })
            )
    for field in ('provenance_name', 'verification_notes'):
        queryset = queryset.exclude(**{field: ''})
    if model is BusStop:
        queryset = queryset.filter(
            Q(locality__isnull=True)
            | Q(
                locality__is_active=True,
                locality__is_verified=True,
                locality__verified_by__isnull=False,
                locality__provenance_name__gt='',
                locality__verification_notes__gt='',
            )
        ).filter(
            Q(locality__isnull=True) | ~Q(locality__provenance='')
        ).filter(
            Q(locality__isnull=True)
            | Q(locality__city_id=F('city_id'))
        ).filter(
            Q(locality__isnull=True)
            | Q(locality__latitude__isnull=True, locality__longitude__isnull=True)
            | Q(
                locality__latitude__isnull=False,
                locality__longitude__isnull=False,
                locality__gps_provenance__gt='',
                locality__gps_source_name__gt='',
            )
        )
    if model in (City, Locality, BusStop):
        queryset = queryset.filter(
            Q(latitude__isnull=True, longitude__isnull=True)
            | Q(
                latitude__isnull=False,
                longitude__isnull=False,
                gps_provenance__gt='',
                gps_source_name__gt='',
            )
        )
    return queryset


def _paginated(qs, request):
    try:
        page = max(int(request.query_params.get('page', 1)), 1)
        page_size = min(max(int(request.query_params.get('page_size', 50)), 1), 200)
    except (TypeError, ValueError):
        return qs[:200], {'page': 1, 'page_size': 200, 'count': qs.count()}
    count = qs.count()
    start = (page - 1) * page_size
    return qs[start:start + page_size], {
        'page': page,
        'page_size': page_size,
        'count': count,
        'total_pages': (count + page_size - 1) // page_size,
    }


class GeographyListAPIView(APIView):
    permission_classes = [AllowAny]
    model = None
    serializer_class = None
    label = ''

    def get(self, request):
        qs = _verified_geo_queryset(self.model.objects.all(), self.model)
        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(name__icontains=search)
        for param, lookup in (
            ('country', 'country_id'),
            ('state', 'state_id'),
            ('district', 'district_id'),
            ('city', 'city_id'),
        ):
            value = (request.query_params.get(param) or '').strip()
            if value and hasattr(self.model, param if param != 'country' else 'country'):
                try:
                    qs = qs.filter(**{lookup: int(value)})
                except ValueError:
                    pass
        kind = (request.query_params.get('kind') or '').strip().upper()
        if kind and hasattr(self.model, 'kind'):
            qs = qs.filter(kind=kind)
        qs, pagination = _paginated(qs, request)
        return api_success(
            f'{self.label} retrieved successfully.',
            {self.label.lower(): self.serializer_class(qs, many=True).data, 'pagination': pagination},
        )


class CountryListAPIView(GeographyListAPIView):
    model = Country
    serializer_class = CountrySerializer
    label = 'Countries'


class StateListAPIView(GeographyListAPIView):
    model = State
    serializer_class = StateSerializer
    label = 'States'


class DistrictListAPIView(GeographyListAPIView):
    model = District
    serializer_class = DistrictSerializer
    label = 'Districts'


class CityListAPIView(GeographyListAPIView):
    model = City
    serializer_class = CitySerializer
    label = 'Cities'


class TownListAPIView(GeographyListAPIView):
    model = City
    serializer_class = CitySerializer
    label = 'Towns'

    def get(self, request):
        qs = _verified_geo_queryset(City.objects.filter(kind=City.LocationKind.TOWN), City)
        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(name__icontains=search)
        district = (request.query_params.get('district') or '').strip()
        if district:
            try:
                qs = qs.filter(district_id=int(district))
            except ValueError:
                pass
        qs, pagination = _paginated(qs, request)
        return api_success(
            'Towns retrieved successfully.',
            {'towns': CitySerializer(qs, many=True).data, 'pagination': pagination},
        )


class VillageListAPIView(GeographyListAPIView):
    model = City
    serializer_class = CitySerializer
    label = 'Villages'

    def get(self, request):
        qs = _verified_geo_queryset(City.objects.filter(kind=City.LocationKind.VILLAGE), City)
        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(name__icontains=search)
        district = (request.query_params.get('district') or '').strip()
        if district:
            try:
                qs = qs.filter(district_id=int(district))
            except ValueError:
                pass
        qs, pagination = _paginated(qs, request)
        return api_success(
            'Villages retrieved successfully.',
            {'villages': CitySerializer(qs, many=True).data, 'pagination': pagination},
        )


class GeographyDemoAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        demo_records = {'provenance': 'GEOGRAPHY_DEMO_DATA'}
        return api_success(
            'Synthetic geography demo data retrieved. These records are not verified real-world locations.',
            {
                'is_demo_data': True,
                'warning': 'Synthetic demonstration records only. Not verified, not for bookings, and have no real GPS coordinates.',
                'states': StateSerializer(
                    State.objects.filter(**demo_records, name__startswith='Demo State').order_by('name'),
                    many=True,
                ).data,
                'districts': DistrictSerializer(
                    District.objects.filter(**demo_records, name__startswith='Demo District')
                    .select_related('state')
                    .order_by('name'),
                    many=True,
                ).data,
                'cities': CitySerializer(
                    City.objects.filter(**demo_records, name__startswith='Demo City')
                    .select_related('district', 'district__state')
                    .order_by('name'),
                    many=True,
                ).data,
                'localities': LocalitySerializer(
                    Locality.objects.filter(**demo_records, name__startswith='Demo Locality')
                    .select_related('city')
                    .order_by('name'),
                    many=True,
                ).data,
                'stops': BusStopSerializer(
                    BusStop.objects.filter(**demo_records, name__startswith='Demo Bus Stop')
                    .select_related('city', 'locality')
                    .order_by('name'),
                    many=True,
                ).data,
                'csv_stops': BusStopSerializer(
                    BusStop.objects.filter(
                        source_type='DEMO_DATA',
                        provenance='DEMO_DATA',
                        is_active=True,
                    )
                    .select_related(
                        'city__district__state__country',
                        'locality',
                    )
                    .order_by('name', 'code'),
                    many=True,
                ).data,
            },
        )


class LocationListAPIView(GeographyListAPIView):
    model = Locality
    serializer_class = LocalitySerializer
    label = 'Locations'


class StopListAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = _verified_geo_queryset(
            BusStop.objects.select_related('city', 'locality'),
            BusStop,
        )
        search = (request.query_params.get('search') or '').strip()
        city = (request.query_params.get('city') or '').strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search))
        if city:
            qs = qs.filter(city__name__icontains=city)
        district = (request.query_params.get('district') or '').strip()
        if district:
            try:
                qs = qs.filter(city__district_id=int(district))
            except ValueError:
                pass
        qs, pagination = _paginated(qs, request)
        return api_success(
            'Bus stops retrieved successfully.',
            {'stops': BusStopSerializer(qs, many=True).data, 'pagination': pagination},
        )


class StopDetailAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        stop = _verified_geo_queryset(
            BusStop.objects.select_related('city', 'locality'),
            BusStop,
        ).filter(pk=pk).first()
        if stop is None:
            return api_error('Bus stop not found.', status_code=404)
        return api_success('Bus stop retrieved successfully.', {'stop': BusStopSerializer(stop).data})


class GeographySearchAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        query = (request.query_params.get('q') or '').strip()
        if len(query) < 2:
            return api_error(
                'Search query must contain at least 2 characters.',
                {'q': ['Enter at least 2 characters.']},
                400,
            )
        cities = _verified_geo_queryset(City.objects.all(), City).filter(
            name__icontains=query,
        )[:20]
        localities = _verified_geo_queryset(
            Locality.objects.select_related('city'),
            Locality,
        ).filter(name__icontains=query)[:30]
        stops = _verified_geo_queryset(
            BusStop.objects.select_related('city', 'locality'),
            BusStop,
        ).filter(
            Q(name__icontains=query) | Q(code__icontains=query)
        )[:30]
        return api_success('Geography search completed.', {
            'cities': CitySerializer(cities, many=True).data,
            'locations': LocalitySerializer(localities, many=True).data,
            'stops': BusStopSerializer(stops, many=True).data,
        })


class PickupPointListAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        stops = _verified_geo_queryset(
            BusStop.objects.select_related('city', 'locality'),
            BusStop,
        ).filter(is_pickup=True, is_approved_pickup=True)
        search = (request.query_params.get('search') or '').strip()
        if search:
            stops = stops.filter(
                Q(name__icontains=search)
                | Q(code__icontains=search)
                | Q(city__name__icontains=search)
            )
        return api_success(
            'Approved pickup points retrieved successfully.',
            {'pickup_points': BusStopSerializer(stops, many=True).data},
        )


class GeographyAdminCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, model_name):
        models = {
            'countries': Country,
            'states': State,
            'districts': District,
            'cities': City,
            'locations': Locality,
            'stops': BusStop,
        }
        serializer_map = {
            'countries': CountrySerializer,
            'states': StateSerializer,
            'districts': DistrictSerializer,
            'cities': CitySerializer,
            'locations': LocalitySerializer,
            'stops': BusStopSerializer,
        }
        model = models.get(model_name)
        if model is None:
            return api_error('Unknown geography resource.', status_code=404)
        serializer = serializer_map[model_name](data=request.data)
        if not serializer.is_valid():
            return api_error('Geography record creation failed.', serializer.errors, 400)
        try:
            with transaction.atomic():
                obj = serializer.save()
                obj.full_clean()
        except (DjangoValidationError, IntegrityError) as exc:
            return api_error('Geography record validation failed.', {'detail': str(exc)}, 400)
        return api_success(
            'Geography record created successfully.',
            {'record': serializer.data},
            201,
        )


class GeographyAdminUpdateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def patch(self, request, model_name, pk):
        models = {
            'countries': Country,
            'states': State,
            'districts': District,
            'cities': City,
            'locations': Locality,
            'stops': BusStop,
        }
        model = models.get(model_name)
        if model is None:
            return api_error('Unknown geography resource.', status_code=404)
        obj = model.objects.filter(pk=pk).first()
        if obj is None:
            return api_error('Geography record not found.', status_code=404)
        serializer_map = {
            'countries': CountrySerializer,
            'states': StateSerializer,
            'districts': DistrictSerializer,
            'cities': CitySerializer,
            'locations': LocalitySerializer,
            'stops': BusStopSerializer,
        }
        serializer = serializer_map[model_name](obj, data=request.data, partial=True)
        if not serializer.is_valid():
            return api_error('Geography update failed.', serializer.errors, 400)
        try:
            with transaction.atomic():
                obj = serializer.save()
                obj.full_clean()
        except (DjangoValidationError, IntegrityError) as exc:
            return api_error('Geography update validation failed.', {'detail': str(exc)}, 400)
        return api_success('Geography record updated successfully.', {'record': serializer.data})


class GeographyAdminListAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        return api_success('Geography administration data retrieved.', {
            'countries': CountrySerializer(Country.objects.all(), many=True).data,
            'states': StateSerializer(State.objects.all(), many=True).data,
            'districts': DistrictSerializer(
                District.objects.select_related('state').all(),
                many=True,
            ).data,
            'cities': CitySerializer(
                City.objects.select_related('district', 'district__state').all(),
                many=True,
            ).data,
            'locations': LocalitySerializer(
                Locality.objects.select_related('city').all(),
                many=True,
            ).data,
            'stops': BusStopSerializer(
                BusStop.objects.select_related('city', 'locality').all(),
                many=True,
            ).data,
        })


class GeographyAdminVerifyAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, model_name, pk):
        model_map = {
            'countries': Country,
            'states': State,
            'districts': District,
            'cities': City,
            'locations': Locality,
            'stops': BusStop,
        }
        model = model_map.get(model_name)
        if model is None:
            return api_error('Unknown geography resource.', status_code=404)
        obj = model.objects.filter(pk=pk).first()
        if obj is None:
            return api_error('Geography record not found.', status_code=404)
        source = _http_source(request.data.get('provenance'))
        if source is None:
            return api_error(
                'Verification source is required.',
                {'provenance': ['Provide a valid HTTP or HTTPS source URL.']},
                400,
            )
        source_name = _required_text(request.data.get('provenance_name'), 150)
        verification_notes = _required_text(request.data.get('verification_notes'), 4000)
        if source_name is None or verification_notes is None:
            return api_error(
                'Named verification evidence is required.',
                {
                    'provenance_name': ['Provide the name of the authoritative source (up to 150 characters).'],
                    'verification_notes': ['Provide concise evidence notes (up to 4000 characters).'],
                },
                400,
            )
        if any(
            not _has_verified_record_evidence(parent)
            for parent in _verified_parent_records(obj)
        ):
            return api_error(
                'Parent geography records must be verified before this record.',
                {'parent': ['Verify the state, district, city, and locality hierarchy first.']},
                400,
            )
        if isinstance(obj, (City, Locality, BusStop)):
            has_coordinates = obj.latitude is not None or obj.longitude is not None
            gps_source = _http_source(request.data.get('gps_provenance'))
            gps_source_name = _required_text(request.data.get('gps_source_name'), 150)
            if has_coordinates:
                if gps_source is None or gps_source_name is None:
                    return api_error(
                        'Named GPS provenance is required for supplied coordinates.',
                        {
                            'gps_provenance': ['Provide a valid HTTP or HTTPS source or remove the coordinates.'],
                            'gps_source_name': ['Provide the name of the GPS source.'],
                        },
                        400,
                    )
            if has_coordinates:
                obj.gps_provenance = gps_source
                obj.gps_source_name = gps_source_name
        if isinstance(obj, BusStop):
            is_pickup = request.data.get('is_pickup')
            approve_pickup = request.data.get('approve_pickup')
            if is_pickup is not None and not isinstance(is_pickup, bool):
                return api_error(
                    'Pickup classification must be a boolean.',
                    {'is_pickup': ['Provide true or false.']},
                    400,
                )
            if approve_pickup is not None and not isinstance(approve_pickup, bool):
                return api_error(
                    'Pickup approval must be a boolean.',
                    {'approve_pickup': ['Provide true or false.']},
                    400,
                )
            if approve_pickup and not is_pickup:
                return api_error(
                    'An approved pickup point must be explicitly classified as a pickup.',
                    {'is_pickup': ['Set is_pickup=true before approving.']},
                    400,
                )
            obj.is_pickup = bool(is_pickup)
            obj.is_approved_pickup = bool(approve_pickup and is_pickup)
        obj.provenance = source
        obj.provenance_name = source_name
        obj.verification_notes = verification_notes
        obj.is_verified = True
        obj.verified_by = request.user
        obj.verified_at = timezone.now()
        try:
            obj.full_clean()
            obj.save()
        except DjangoValidationError as exc:
            return api_error('Geography verification failed.', {'detail': exc.messages}, 400)
        return api_success(
            'Geography verification recorded.',
            {'record': {
                'id': obj.pk,
                'name': getattr(obj, 'name', ''),
                'is_verified': obj.is_verified,
                'verified_by': obj.verified_by_id,
                'verified_at': obj.verified_at,
                'provenance': obj.provenance,
                'provenance_name': obj.provenance_name,
                'verification_notes': obj.verification_notes,
                'gps_provenance': getattr(obj, 'gps_provenance', ''),
                'gps_source_name': getattr(obj, 'gps_source_name', ''),
            }},
        )


class GeographyAdminRejectAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, model_name, pk):
        model_map = {
            'countries': Country,
            'states': State,
            'districts': District,
            'cities': City,
            'towns': City,
            'villages': City,
            'locations': Locality,
            'stops': BusStop,
        }
        model = model_map.get(model_name)
        if model is None:
            return api_error('Unknown geography resource.', status_code=404)
        obj = model.objects.filter(pk=pk).first()
        if obj is None:
            return api_error('Geography record not found.', status_code=404)
        reason = _required_text(request.data.get('rejection_reason'), 4000)
        if reason is None:
            return api_error(
                'A rejection reason is required.',
                {'rejection_reason': ['Provide concise rejection evidence.']},
                400,
            )
        obj.is_verified = False
        obj.is_active = False
        obj.rejection_reason = reason
        obj.verified_by = None
        obj.verified_at = None
        if isinstance(obj, BusStop):
            obj.is_approved_pickup = False
        obj.save(update_fields=[
            'is_verified', 'is_active', 'rejection_reason',
            'verified_by', 'verified_at',
            'is_approved_pickup' if isinstance(obj, BusStop) else 'updated_at',
            'updated_at',
        ])
        return api_success(
            'Geography record rejected and removed from public results.',
            {'record': {'id': obj.pk, 'name': obj.name, 'is_active': obj.is_active,
                        'is_verified': obj.is_verified, 'rejection_reason': obj.rejection_reason}},
        )
