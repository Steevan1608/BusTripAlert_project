from django.shortcuts import get_object_or_404
from django.db.models import Q
from django.utils import timezone
from django.db import transaction
from django.db.models import F, Max
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.api_views import api_error, api_success
from apps.accounts.permissions import IsAdminRole, IsOperator
from apps.operators.permissions import IsApprovedOperator
from apps.routes.models import Route, RouteStop, TripSchedule
from apps.routes.serializers import RouteSerializer, RouteStopSerializer, TripScheduleSerializer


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


class RouteListCreateAPIView(APIView):
    permission_classes = [AllowAny]

    def get_permissions(self):
        if self.request.method == 'GET':
            return [AllowAny()]
        if self.request.method == 'POST':
            return [IsAuthenticated()]
        return [IsAuthenticated()]

    def get(self, request):
        if getattr(request.user, 'is_admin_role', False):
            routes = Route.objects.select_related('operator').all()
        elif getattr(request.user, 'is_operator', False):
            routes = Route.objects.select_related('operator').filter(operator__user=request.user)
        else:
            routes = Route.objects.select_related('operator').filter(
                is_active=True,
                approval_status=Route.ApprovalStatus.APPROVED,
            )
            routes = [route for route in routes if route.eligibility()['eligible']]
        return api_success('Routes retrieved successfully.', {'routes': RouteSerializer(routes, many=True).data})

    def post(self, request):
        if not request.user.is_admin_role and not request.user.is_operator:
            return api_error('Operator or admin access is required.', status_code=403)
        if request.user.is_operator and not IsApprovedOperator().has_permission(request, self):
            return api_error('Operator approval is required to create routes.', status_code=403)
        serializer = RouteSerializer(data=request.data)
        if not serializer.is_valid():
            return api_error('Route creation failed.', serializer.errors, 400)
        operator = request.user.operator_profile if request.user.is_operator else None
        route = serializer.save(operator=operator)
        return api_success('Route created successfully.', {'route': RouteSerializer(route).data}, 201)


class RouteDetailAPIView(APIView):
    permission_classes = [AllowAny]

    def get_permissions(self):
        if self.request.method == 'GET':
            return [AllowAny()]
        return [IsAuthenticated(), IsOperator(), IsApprovedOperator()]

    def _get_route(self, request, pk):
        route = Route.objects.select_related('operator', 'operator__user').filter(pk=pk).first()
        if route is None:
            return None
        if request.user.is_admin_role:
            return route
        if not request.user.is_authenticated or not request.user.is_operator:
            return False
        if route.operator is None:
            return False
        if route.operator.user_id != request.user.id:
            return False
        return route

    def get(self, request, pk):
        route = Route.objects.select_related('operator', 'operator__user').filter(pk=pk).first()
        if request.method == 'GET' and not request.user.is_authenticated:
            if (
                route is None
                or not route.is_active
                or route.approval_status != Route.ApprovalStatus.APPROVED
                or not route.eligibility()['eligible']
            ):
                return api_error('Approved route not found.', status_code=404)
        elif request.method == 'GET' and not request.user.is_admin_role and not request.user.is_operator:
            if (
                route is None
                or not route.is_active
                or route.approval_status != Route.ApprovalStatus.APPROVED
                or not route.eligibility()['eligible']
            ):
                return api_error('Approved route not found.', status_code=404)
        else:
            route = self._get_route(request, pk)
        if route is False:
            return api_error('You do not have permission to access this route.', status_code=403)
        if route is None:
            return api_error('Route not found.', status_code=404)
        return api_success('Route retrieved successfully.', {'route': RouteSerializer(route).data})

    def patch(self, request, pk):
        return self._update(request, pk, True)

    def put(self, request, pk):
        return self._update(request, pk, False)

    def _update(self, request, pk, partial):
        route = self._get_route(request, pk)
        if route is False:
            return api_error('You do not have permission to modify this route.', status_code=403)
        if route is None:
            return api_error('Route not found.', status_code=404)
        serializer = RouteSerializer(route, data=request.data, partial=partial)
        if not serializer.is_valid():
            return api_error('Route update failed.', serializer.errors, 400)
        serializer.save()
        return api_success('Route updated successfully.', {'route': serializer.data})

    def delete(self, request, pk):
        route = self._get_route(request, pk)
        if route is False:
            return api_error('You do not have permission to delete this route.', status_code=403)
        if route is None:
            return api_error('Route not found.', status_code=404)
        route.delete()
        return api_success('Route deleted successfully.')


class RouteStopListCreateAPIView(APIView):
    permission_classes = [AllowAny]

    def get_permissions(self):
        if self.request.method == 'GET':
            return [AllowAny()]
        return [IsAuthenticated()]

    def _get_owned_route(self, request, route_pk):
        routes = Route.objects.filter(pk=route_pk)
        if request.user.is_admin_role:
            return routes.first()
        if not request.user.is_operator:
            return None
        if not IsApprovedOperator().has_permission(request, self):
            return None
        return routes.filter(operator__user=request.user).first()

    def get(self, request, route_pk):
        route = Route.objects.filter(
            pk=route_pk,
            is_active=True,
            approval_status=Route.ApprovalStatus.APPROVED,
        ).first()
        if route is None:
            if request.user.is_authenticated:
                route = Route.objects.filter(pk=route_pk).first()
                if route and request.user.is_admin_role:
                    pass
                elif route and request.user.is_authenticated and request.user.is_operator and route.operator.user_id == request.user.id:
                    pass
                else:
                    return api_error('Approved route not found.', status_code=404)
            else:
                return api_error('Approved route not found.', status_code=404)
        stops = route.ordered_stops
        return api_success('Route stops retrieved successfully.', {'stops': RouteStopSerializer(stops, many=True).data})

    def post(self, request, route_pk):
        route = self._get_owned_route(request, route_pk)
        if route is None:
            return api_error('Route not found or not owned by this operator.', status_code=404)
        serializer = RouteStopSerializer(data=request.data, context={'route': route})
        if not serializer.is_valid():
            return api_error('Route stop creation failed.', serializer.errors, 400)
        stop = serializer.save(route=route)
        route.approval_status = Route.ApprovalStatus.DRAFT
        route.verification_status = 'UNVERIFIED'
        route.verified_by = None
        route.verified_at = None
        route.save(update_fields=[
            'approval_status',
            'verification_status',
            'verified_by',
            'verified_at',
            'updated_at',
        ])
        return api_success('Route stop created successfully.', {'stop': RouteStopSerializer(stop).data}, 201)


class RouteStopDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_stop(self, request, route_pk, pk):
        stops = RouteStop.objects.select_related(
            'route',
            'route__operator',
            'geography_stop',
        ).filter(
            pk=pk,
            route_id=route_pk,
        )
        if request.user.is_admin_role:
            return stops.first()
        if not request.user.is_operator or not IsApprovedOperator().has_permission(request, self):
            return None
        return stops.filter(route__operator__user=request.user).first()

    def get(self, request, route_pk, pk):
        stop = self._get_stop(request, route_pk, pk)
        if stop is None:
            return api_error('Route stop not found.', status_code=404)
        return api_success('Route stop retrieved successfully.', {'stop': RouteStopSerializer(stop).data})

    def patch(self, request, route_pk, pk):
        stop = self._get_stop(request, route_pk, pk)
        if stop is None:
            return api_error('Route stop not found.', status_code=404)
        serializer = RouteStopSerializer(
            stop,
            data=request.data,
            partial=True,
            context={'route': stop.route},
        )
        if not serializer.is_valid():
            return api_error('Route stop update failed.', serializer.errors, 400)
        serializer.save()
        stop.route.approval_status = Route.ApprovalStatus.DRAFT
        stop.route.verification_status = 'UNVERIFIED'
        stop.route.verified_by = None
        stop.route.verified_at = None
        stop.route.save(update_fields=[
            'approval_status',
            'verification_status',
            'verified_by',
            'verified_at',
            'updated_at',
        ])
        return api_success('Route stop updated successfully.', {'stop': serializer.data})

    def delete(self, request, route_pk, pk):
        stop = self._get_stop(request, route_pk, pk)
        if stop is None:
            return api_error('Route stop not found.', status_code=404)
        stop.delete()
        stop.route.approval_status = Route.ApprovalStatus.DRAFT
        stop.route.verification_status = 'UNVERIFIED'
        stop.route.verified_by = None
        stop.route.verified_at = None
        stop.route.save(update_fields=[
            'approval_status',
            'verification_status',
            'verified_by',
            'verified_at',
            'updated_at',
        ])
        return api_success('Route stop deleted successfully.')


class RouteStopReorderAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, route_pk):
        route = Route.objects.filter(pk=route_pk).first()
        if route is None:
            return api_error('Route not found.', status_code=404)
        if not request.user.is_admin_role:
            if not request.user.is_operator or route.operator_id is None or route.operator.user_id != request.user.id:
                return api_error('You do not have permission to reorder these route stops.', status_code=403)
            if not IsApprovedOperator().has_permission(request, self):
                return api_error('Operator approval is required.', status_code=403)
        stop_ids = request.data.get('stop_ids')
        existing_ids = list(route.stops.filter(is_active=True).values_list('id', flat=True))
        if (
            not isinstance(stop_ids, list)
            or len(stop_ids) != len(existing_ids)
            or len(set(stop_ids)) != len(stop_ids)
            or set(stop_ids) != set(existing_ids)
        ):
            return api_error(
                'Stop ordering must include every active stop exactly once.',
                {'stop_ids': ['Provide all current route stop ids in the desired order.']},
                400,
            )
        with transaction.atomic():
            offset = (route.stops.aggregate(maximum=Max('sequence'))['maximum'] or 0) + len(stop_ids) + 1
            route.stops.filter(is_active=True).update(sequence=F('sequence') + offset)
            for sequence, stop_id in enumerate(stop_ids, start=1):
                route.stops.filter(pk=stop_id).update(sequence=sequence)
            route.approval_status = Route.ApprovalStatus.DRAFT
            route.verification_status = 'UNVERIFIED'
            route.verified_by = None
            route.verified_at = None
            route.save(update_fields=[
                'approval_status',
                'verification_status',
                'verified_by',
                'verified_at',
                'updated_at',
            ])
        ordered = route.ordered_stops
        return api_success(
            'Route stops reordered successfully.',
            {'stops': RouteStopSerializer(ordered, many=True).data},
        )


class ScheduleListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.request.method == 'GET':
            return super().get_permissions()
        return [IsAuthenticated(), IsOperator(), IsApprovedOperator()]

    def get(self, request):
        if request.user.is_admin_role:
            schedules = TripSchedule.objects.select_related('operator', 'route', 'bus').all()
        elif request.user.is_operator:
            schedules = TripSchedule.objects.select_related('operator', 'route', 'bus').filter(operator__user=request.user)
        else:
            schedules = TripSchedule.objects.select_related('operator', 'route', 'bus').filter(
                status=TripSchedule.Status.SCHEDULED,
                route__is_active=True,
                route__approval_status=Route.ApprovalStatus.APPROVED,
                bus__is_active=True,
            )
        return api_success('Schedules retrieved successfully.', {'schedules': TripScheduleSerializer(schedules, many=True).data})

    def post(self, request):
        operator = request.user.operator_profile
        serializer = TripScheduleSerializer(data=request.data, context={'operator': operator})
        if not serializer.is_valid():
            return api_error('Schedule creation failed.', serializer.errors, 400)
        route = serializer.validated_data['route']
        if route.approval_status != Route.ApprovalStatus.APPROVED or not route.eligibility()['eligible']:
            return api_error(
                'Schedules can only use routes approved and eligible for journey creation.',
                {'route': ['Route is not approved and eligible.']},
                400,
            )
        schedule = serializer.save(operator=operator)
        return api_success('Schedule created successfully.', {'schedule': TripScheduleSerializer(schedule).data}, 201)


class ScheduleDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_schedule(self, request, pk):
        schedule = TripSchedule.objects.select_related('operator', 'route', 'bus').filter(pk=pk).first()
        if schedule is None:
            return None
        if not request.user.is_admin_role and schedule.operator.user_id != request.user.id:
            return False
        return schedule

    def get(self, request, pk):
        schedule = self._get_schedule(request, pk)
        if schedule is False:
            return api_error('You do not have permission to access this schedule.', status_code=403)
        if schedule is None:
            return api_error('Schedule not found.', status_code=404)
        return api_success('Schedule retrieved successfully.', {'schedule': TripScheduleSerializer(schedule).data})

    def patch(self, request, pk):
        return self._update(request, pk, True)

    def _update(self, request, pk, partial):
        schedule = self._get_schedule(request, pk)
        if schedule is False:
            return api_error('You do not have permission to modify this schedule.', status_code=403)
        if schedule is None:
            return api_error('Schedule not found.', status_code=404)
        context = {'operator': schedule.operator} if request.user.is_operator else {}
        serializer = TripScheduleSerializer(schedule, data=request.data, partial=partial, context=context)
        if not serializer.is_valid():
            return api_error('Schedule update failed.', serializer.errors, 400)
        serializer.save()
        return api_success('Schedule updated successfully.', {'schedule': serializer.data})

    def delete(self, request, pk):
        schedule = self._get_schedule(request, pk)
        if schedule is False:
            return api_error('You do not have permission to delete this schedule.', status_code=403)
        if schedule is None:
            return api_error('Schedule not found.', status_code=404)
        schedule.delete()
        return api_success('Schedule deleted successfully.')


class RouteSearchAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        query = (request.query_params.get('q') or '').strip()
        if len(query) < 2:
            return api_error(
                'Search query must contain at least 2 characters.',
                {'q': ['Enter at least 2 characters.']},
                400,
            )
        routes = Route.objects.filter(is_active=True)
        if getattr(request.user, 'is_admin_role', False):
            pass
        elif getattr(request.user, 'is_operator', False):
            routes = routes.filter(operator__user=request.user)
        else:
            routes = routes.filter(approval_status=Route.ApprovalStatus.APPROVED)
        routes = routes.filter(
            Q(name__icontains=query)
            | Q(origin__icontains=query)
            | Q(destination__icontains=query)
            | Q(unique_identifier__icontains=query)
        )
        if not request.user.is_authenticated or (
            not request.user.is_admin_role and not request.user.is_operator
        ):
            routes = [route for route in routes if route.eligibility()['eligible']]
        return api_success(
            'Approved route search completed.',
            {'routes': RouteSerializer(routes, many=True).data},
        )


class RouteMapAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        route = Route.objects.filter(
            pk=pk,
            is_active=True,
            approval_status=Route.ApprovalStatus.APPROVED,
        ).first()
        if route is None:
            return api_error('Approved route not found.', status_code=404)
        if not route.eligibility()['eligible']:
            return api_error('Approved route is no longer eligible.', status_code=409)
        stops = []
        for stop in route.ordered_stops:
            if stop.gps_status == 'VERIFIED' and stop.latitude is not None and stop.longitude is not None:
                stops.append({
                    'id': stop.id,
                    'name': stop.name,
                    'sequence': stop.sequence,
                    'latitude': str(stop.latitude),
                    'longitude': str(stop.longitude),
                    'gps_status': stop.gps_status,
                    'gps_source_name': stop.gps_source_name,
                    'gps_provenance': stop.gps_provenance,
                    'provenance_name': stop.provenance_name,
                    'provenance': stop.provenance,
                })
        return api_success('Verified route map data retrieved successfully.', {
            'route_id': route.id,
            'unique_identifier': route.unique_identifier,
            'geometry': route.geometry,
            'geometry_provenance': route.geometry_provenance,
            'geometry_source_name': route.geometry_source_name,
            'verified_stops': stops,
        })


class RouteEligibilityAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        route = Route.objects.filter(pk=pk, is_active=True).first()
        if route is None:
            return api_error('Route not found.', status_code=404)
        if route.approval_status != Route.ApprovalStatus.APPROVED:
            if not request.user.is_authenticated:
                return api_error('Approved route not found.', status_code=404)
            if not request.user.is_admin_role and (
                not request.user.is_operator
                or route.operator_id is None
                or route.operator.user_id != request.user.id
            ):
                return api_error('You do not have permission to inspect this route.', status_code=403)
        return api_success(
            'Route eligibility evaluated successfully.',
            {'eligibility': route.eligibility()},
        )


class RouteAdminApproveAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, pk):
        route = Route.objects.filter(pk=pk).first()
        if route is None:
            return api_error('Route not found.', status_code=404)
        eligibility = route.eligibility()
        if not eligibility['eligible']:
            return api_error(
                'Route does not meet approval eligibility requirements.',
                {'eligibility': eligibility},
                400,
            )
        route.approval_status = Route.ApprovalStatus.APPROVED
        route.verification_status = 'VERIFIED'
        route.rejection_reason = ''
        route.rejected_by = None
        route.rejected_at = None
        route.save(update_fields=[
            'approval_status', 'verification_status', 'rejection_reason',
            'rejected_by', 'rejected_at', 'updated_at',
        ])
        return api_success(
            'Route approved successfully.',
            {'route': RouteSerializer(route).data},
        )


class RouteSubmitAPIView(APIView):
    permission_classes = [IsAuthenticated, IsOperator, IsApprovedOperator]

    def post(self, request, pk):
        route = Route.objects.filter(pk=pk).first()
        if route is None:
            return api_error('Route not found.', status_code=404)
        if route.operator_id is None or route.operator.user_id != request.user.id:
            return api_error('You do not own this route.', status_code=403)
        eligibility = route.eligibility()
        if (
            route.verification_status != 'VERIFIED'
            or not route.verified_by_id
            or not route.provenance.strip()
            or not route.provenance_name.strip()
            or not route.verification_notes.strip()
        ):
            return api_error(
                'Route evidence must be verified before submission.',
                {'eligibility': eligibility},
                400,
            )
        if not eligibility['eligible']:
            return api_error(
                'Route does not meet submission eligibility requirements.',
                {'eligibility': eligibility},
                400,
            )
        route.approval_status = Route.ApprovalStatus.PENDING
        route.rejection_reason = ''
        route.rejected_by = None
        route.rejected_at = None
        route.save(update_fields=[
            'approval_status', 'rejection_reason', 'rejected_by', 'rejected_at', 'updated_at',
        ])
        return api_success(
            'Route submitted for administrator approval.',
            {'route': RouteSerializer(route).data},
        )


class RouteAdminRejectAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, pk):
        route = Route.objects.filter(pk=pk).first()
        if route is None:
            return api_error('Route not found.', status_code=404)
        reason = _required_text(request.data.get('rejection_reason'), 4000)
        if reason is None:
            return api_error(
                'A rejection reason is required.',
                {'rejection_reason': ['Provide concise rejection evidence.']},
                400,
            )
        route.approval_status = Route.ApprovalStatus.REJECTED
        route.rejection_reason = reason
        route.rejected_by = request.user
        route.rejected_at = timezone.now()
        route.save(update_fields=[
            'approval_status', 'rejection_reason', 'rejected_by', 'rejected_at', 'updated_at',
        ])
        return api_success(
            'Route rejected.',
            {'route': RouteSerializer(route).data},
        )


class RouteAdminVerifyAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, pk):
        route = Route.objects.filter(pk=pk).first()
        if route is None:
            return api_error('Route not found.', status_code=404)
        provenance = _http_source(request.data.get('provenance'))
        if provenance is None:
            return api_error(
                'A verifiable route data source is required.',
                {'provenance': ['Provide a valid HTTP or HTTPS source URL.']},
                400,
            )
        provenance_name = _required_text(request.data.get('provenance_name'), 150)
        verification_notes = _required_text(request.data.get('verification_notes'), 4000)
        if provenance_name is None or verification_notes is None:
            return api_error(
                'Named route verification evidence is required.',
                {
                    'provenance_name': ['Provide the name of the authoritative source.'],
                    'verification_notes': ['Provide concise evidence notes.'],
                },
                400,
            )
        geometry_was_provided = 'geometry' in request.data
        geometry = request.data.get('geometry', route.geometry)
        if geometry_was_provided and geometry == {}:
            route.geometry = {}
            route.geometry_provenance = ''
            route.geometry_source_name = ''
            route.geometry_verified_by = None
            route.geometry_verified_at = None
        elif geometry:
            raw_geometry_source = request.data.get('geometry_provenance')
            raw_geometry_source_name = request.data.get('geometry_source_name')
            if not geometry_was_provided and not raw_geometry_source:
                raw_geometry_source = route.geometry_provenance
                raw_geometry_source_name = route.geometry_source_name
            geometry_provenance = _http_source(raw_geometry_source)
            geometry_source_name = _required_text(raw_geometry_source_name, 150)
            if geometry_provenance is None or geometry_source_name is None:
                return api_error(
                    'Route geometry must have named independent source evidence.',
                    {
                        'geometry_provenance': ['Provide a valid HTTP or HTTPS source URL.'],
                        'geometry_source_name': ['Provide the name of the geometry source.'],
                    },
                    400,
                )
            coordinates = geometry.get('coordinates') if isinstance(geometry, dict) else None
            if (
                not isinstance(geometry, dict)
                or geometry.get('type') != 'LineString'
                or not isinstance(coordinates, list)
                or len(coordinates) < 2
                or any(
                    not isinstance(point, (list, tuple))
                    or len(point) != 2
                    or not isinstance(point[0], (int, float))
                    or isinstance(point[0], bool)
                    or not isinstance(point[1], (int, float))
                    or isinstance(point[1], bool)
                    or not -180 <= point[0] <= 180
                    or not -90 <= point[1] <= 90
                    for point in coordinates
                )
            ):
                return api_error(
                    'Route geometry is not valid GeoJSON LineString coordinates.',
                    {'geometry': ['Provide at least two valid longitude/latitude pairs.']},
                    400,
                )
            route.geometry = geometry
            route.geometry_provenance = geometry_provenance
            route.geometry_source_name = geometry_source_name
            if geometry_was_provided or route.geometry_verified_by_id is None:
                route.geometry_verified_by = request.user
                route.geometry_verified_at = timezone.now()
        elif geometry_was_provided:
            return api_error(
                'Route geometry must be a GeoJSON LineString or an empty object.',
                {'geometry': ['Provide a valid LineString or an empty object to clear it.']},
                400,
            )
        route.provenance = provenance
        route.provenance_name = provenance_name
        route.verification_notes = verification_notes
        route.verified_by = request.user
        route.verified_at = timezone.now()
        route.verification_status = 'VERIFIED'
        route.approval_status = Route.ApprovalStatus.PENDING
        route.save(update_fields=[
            'provenance',
            'provenance_name',
            'verification_notes',
            'geometry',
            'geometry_provenance',
            'geometry_source_name',
            'geometry_verified_by',
            'geometry_verified_at',
            'verified_by',
            'verified_at',
            'verification_status',
            'approval_status',
            'updated_at',
        ])
        return api_success(
            'Route verification recorded. Verify each stop before approval.',
            {'route': RouteSerializer(route).data},
        )


class RouteStopAdminVerifyAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, route_pk, pk):
        stop = RouteStop.objects.select_related('route', 'geography_stop').filter(
            pk=pk,
            route_id=route_pk,
        ).first()
        if stop is None:
            return api_error('Route stop not found.', status_code=404)
        if (
            stop.geography_stop_id is None
            or not stop.geography_stop.has_verified_geography
        ):
            return api_error(
                'The linked geography stop must be verified before route-stop verification.',
                {'geography_stop': ['Verify the master geography stop first.']},
                400,
            )
        provenance = _http_source(request.data.get('provenance'))
        if provenance is None:
            return api_error(
                'A verifiable stop source is required.',
                {'provenance': ['Provide a valid HTTP or HTTPS source URL.']},
                400,
            )
        provenance_name = _required_text(request.data.get('provenance_name'), 150)
        verification_notes = _required_text(request.data.get('verification_notes'), 4000)
        if provenance_name is None or verification_notes is None:
            return api_error(
                'Named stop verification evidence is required.',
                {
                    'provenance_name': ['Provide the name of the authoritative source.'],
                    'verification_notes': ['Provide concise evidence notes.'],
                },
                400,
            )
        has_coordinates = stop.latitude is not None or stop.longitude is not None
        gps_provenance = _http_source(request.data.get('gps_provenance'))
        gps_source_name = _required_text(request.data.get('gps_source_name'), 150)
        if has_coordinates:
            if gps_provenance is None or gps_source_name is None:
                return api_error(
                    'Named GPS provenance is required when stop coordinates are present.',
                    {
                        'gps_provenance': ['Provide a valid HTTP or HTTPS URL or remove the coordinates.'],
                        'gps_source_name': ['Provide the name of the GPS source.'],
                    },
                    400,
                )
        stop.provenance = provenance
        stop.provenance_name = provenance_name
        stop.verification_notes = verification_notes
        stop.is_verified = True
        stop.verified_by = request.user
        stop.verified_at = timezone.now()
        stop.verification_status = 'VERIFIED'
        if has_coordinates:
            stop.gps_status = 'VERIFIED'
            stop.gps_provenance = gps_provenance
            stop.gps_source_name = gps_source_name
        stop.save(update_fields=[
            'provenance',
            'provenance_name',
            'verification_notes',
            'is_verified',
            'verified_by',
            'verified_at',
            'verification_status',
            'gps_status',
            'gps_provenance',
            'gps_source_name',
            'updated_at',
        ])
        return api_success('Route stop verification recorded.', {'stop': RouteStopSerializer(stop).data})
