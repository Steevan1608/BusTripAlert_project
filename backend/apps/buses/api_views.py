from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response

from apps.accounts.api_views import api_error, api_success
from apps.accounts.permissions import IsAdminRole, IsOperator
from apps.buses.models import Bus
from apps.buses.serializers import BusSerializer
from apps.operators.permissions import IsApprovedOperator


class BusListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.request.method == 'GET':
            return super().get_permissions()
        return [IsAuthenticated(), IsOperator(), IsApprovedOperator()]

    def get(self, request):
        if request.user.is_admin_role:
            buses = Bus.objects.select_related('operator').all()
        elif request.user.is_operator:
            buses = Bus.objects.select_related('operator').filter(operator__user=request.user)
        else:
            buses = Bus.objects.select_related('operator').filter(is_active=True)
        return api_success('Buses retrieved successfully.', {'buses': BusSerializer(buses, many=True).data})

    def post(self, request):
        serializer = BusSerializer(data=request.data)
        if not serializer.is_valid():
            return api_error('Bus creation failed.', serializer.errors, 400)
        bus = serializer.save(operator=request.user.operator_profile)
        return api_success('Bus created successfully.', {'bus': BusSerializer(bus).data}, 201)


class BusDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_bus(self, request, pk):
        bus = Bus.objects.select_related('operator', 'operator__user').filter(pk=pk).first()
        if bus is None:
            return None
        if not request.user.is_admin_role and bus.operator.user_id != request.user.id:
            return Response(status=403)
        return bus

    def get(self, request, pk):
        bus = self._get_bus(request, pk)
        if isinstance(bus, Response):
            return api_error('You do not have permission to access this bus.', status_code=403)
        if bus is None:
            return api_error('Bus not found.', status_code=404)
        return api_success('Bus retrieved successfully.', {'bus': BusSerializer(bus).data})

    def patch(self, request, pk):
        return self._update(request, pk, partial=True)

    def put(self, request, pk):
        return self._update(request, pk, partial=False)

    def _update(self, request, pk, partial):
        bus = self._get_bus(request, pk)
        if isinstance(bus, Response):
            return api_error('You do not have permission to modify this bus.', status_code=403)
        if bus is None:
            return api_error('Bus not found.', status_code=404)
        serializer = BusSerializer(bus, data=request.data, partial=partial)
        if not serializer.is_valid():
            return api_error('Bus update failed.', serializer.errors, 400)
        serializer.save()
        return api_success('Bus updated successfully.', {'bus': serializer.data})

    def delete(self, request, pk):
        bus = self._get_bus(request, pk)
        if isinstance(bus, Response):
            return api_error('You do not have permission to delete this bus.', status_code=403)
        if bus is None:
            return api_error('Bus not found.', status_code=404)
        bus.delete()
        return api_success('Bus deleted successfully.')
