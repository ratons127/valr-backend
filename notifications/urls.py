from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    NotificationViewSet,
    FCMDeviceViewSet,
    NotificationTemplateViewSet,
    NotificationAPIViewSet
)

router = DefaultRouter()
router.register(r'notifications', NotificationViewSet, basename='notification')
router.register(r'devices', FCMDeviceViewSet, basename='fcm-device')
router.register(r'templates', NotificationTemplateViewSet, basename='notification-template')
router.register(r'api', NotificationAPIViewSet, basename='notification-api')

urlpatterns = [
    path('', include(router.urls)),
]