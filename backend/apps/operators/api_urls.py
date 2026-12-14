"""API URL routing for BusTripAlert operators module."""

from django.urls import path

from apps.operators import api_views

app_name = 'operators_api'

urlpatterns = [
    path('register/', api_views.OperatorRegisterAPIView.as_view(), name='register'),
    path('me/', api_views.MyOperatorProfileAPIView.as_view(), name='my_profile'),
    path('workspace/', api_views.ApprovedOperatorWorkspaceAPIView.as_view(), name='workspace'),
    path('profiles/', api_views.OperatorProfileListAPIView.as_view(), name='profile_list'),
    path('profiles/<int:pk>/', api_views.OperatorProfileDetailAPIView.as_view(), name='profile_detail'),
    path('profiles/<int:pk>/approve/', api_views.OperatorApproveAPIView.as_view(), name='profile_approve'),
    path('profiles/<int:pk>/reject/', api_views.OperatorRejectAPIView.as_view(), name='profile_reject'),
]
