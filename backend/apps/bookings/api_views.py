from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.api_views import api_error, api_success
from apps.bookings.models import JourneyRequest
from apps.bookings.serializers import JourneyRequestSerializer
from apps.geography.models import BusStop


class JourneyRequestListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        requests = JourneyRequest.objects.filter(user=request.user).select_related(
            'pickup_stop__city',
            'destination_stop__city',
        )
        return api_success(
            'Your saved journey requests were retrieved.',
            {'journey_requests': JourneyRequestSerializer(requests, many=True).data},
        )

    def post(self, request):
        pickup_id = request.data.get('pickup_stop')
        destination_id = request.data.get('destination_stop')
        if pickup_id is None or destination_id is None:
            return api_error(
                'Pickup and destination stops are required.',
                {
                    'pickup_stop': ['Select a pickup bus stop.'],
                    'destination_stop': ['Select a destination bus stop.'],
                },
                400,
            )
        try:
            pickup = BusStop.objects.select_related(
                'city__district__state__country',
                'locality',
            ).get(pk=pickup_id)
            destination = BusStop.objects.select_related(
                'city__district__state__country',
                'locality',
            ).get(pk=destination_id)
        except (BusStop.DoesNotExist, TypeError, ValueError):
            return api_error('Selected bus stop was not found.', status_code=400)

        if pickup.pk == destination.pk:
            return api_error(
                'Pickup and destination must be different bus stops.',
                {'destination_stop': ['Choose a different destination stop.']},
                400,
            )
        if not pickup.is_active or not destination.is_active:
            return api_error(
                'Inactive stops cannot be selected.',
                {'stops': ['Choose active bus stops.']},
                400,
            )

        is_demo_pair = (
            pickup.source_type == 'DEMO_DATA'
            and destination.source_type == 'DEMO_DATA'
            and pickup.provenance == 'DEMO_DATA'
            and destination.provenance == 'DEMO_DATA'
        )
        if is_demo_pair:
            if (
                pickup.is_verified or destination.is_verified
                or pickup.is_approved_pickup or destination.is_approved_pickup
            ):
                return api_error(
                    'CSV demo records must remain unverified and unapproved.',
                    status_code=400,
                )
        elif (
            not pickup.has_verified_geography
            or not destination.has_verified_geography
            or not pickup.is_pickup
            or not pickup.is_approved_pickup
            or not destination.is_pickup
            or not destination.is_approved_pickup
        ):
            return api_error(
                'Journey requests require verified, approved pickup stops.',
                {'stops': ['Choose stops verified and approved by an administrator.']},
                400,
            )

        journey_request = JourneyRequest.objects.create(
            user=request.user,
            pickup_stop=pickup,
            destination_stop=destination,
            is_demo=is_demo_pair,
        )
        return api_success(
            'Demo journey selection saved. This is not a booking.'
            if is_demo_pair
            else 'Journey request saved.',
            {'journey_request': JourneyRequestSerializer(journey_request).data},
            201,
        )
