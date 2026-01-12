from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.db.models import Q
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import Notification, FCMDevice, NotificationTemplate
from .serializers import (
    NotificationSerializer, 
    NotificationCreateSerializer,
    FCMDeviceSerializer,
    NotificationTemplateSerializer,
    SendNotificationSerializer,
    BulkNotificationSerializer
)
from .firebase_service import firebase_service

User = get_user_model()


class NotificationPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NotificationPagination
    
    def get_queryset(self):
        user = self.request.user
        queryset = Notification.objects.filter(user=user)
        
        is_read = self.request.query_params.get('is_read')
        if is_read is not None:
            queryset = queryset.filter(is_read=is_read.lower() == 'true')
        
        notification_type = self.request.query_params.get('type')
        if notification_type:
            queryset = queryset.filter(notification_type=notification_type)
        
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(message__icontains=search)
            )
        
        return queryset.order_by('-created_at')
    
    def get_serializer_class(self):
        if self.action == 'create':
            return NotificationCreateSerializer
        return NotificationSerializer
    
    @swagger_auto_schema(
        method='post',
        operation_description="Mark notification as read",
        responses={200: "Notification marked as read"}
    )
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.mark_as_read()
        return Response({'status': 'marked as read'})
    
    @swagger_auto_schema(
        method='post',
        operation_description="Mark notification as unread",
        responses={200: "Notification marked as unread"}
    )
    @action(detail=True, methods=['post'])
    def mark_unread(self, request, pk=None):
        notification = self.get_object()
        notification.is_read = False
        notification.read_at = None
        notification.save(update_fields=['is_read', 'read_at'])
        return Response({'status': 'marked as unread'})
    
    @swagger_auto_schema(
        method='post',
        operation_description="Mark all notifications as read",
        responses={200: "All notifications marked as read"}
    )
    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        count = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).update(
            is_read=True,
            read_at=timezone.now()
        )
        return Response({
            'status': 'success',
            'marked_count': count
        })
    
    @swagger_auto_schema(
        method='get',
        operation_description="Get notification statistics",
        responses={200: openapi.Response(
            description="Notification statistics",
            examples={
                "application/json": {
                    "total": 50,
                    "unread": 5,
                    "read": 45,
                    "by_type": {"info": 20, "success": 15, "warning": 10, "error": 5}
                }
            }
        )}
    )
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get notification statistics for current user"""
        queryset = self.get_queryset()
        
        total = queryset.count()
        unread = queryset.filter(is_read=False).count()
        read = total - unread
        
        # Get count by type
        by_type = {}
        for choice in Notification.NOTIFICATION_TYPES:
            type_code = choice[0]
            by_type[type_code] = queryset.filter(notification_type=type_code).count()
        
        return Response({
            'total': total,
            'unread': unread,
            'read': read,
            'by_type': by_type
        })
    
    @swagger_auto_schema(
        method='post',
        request_body=BulkNotificationSerializer,
        operation_description="Perform bulk actions on notifications",
        responses={200: "Bulk action completed"}
    )
    @action(detail=False, methods=['post'])
    def bulk_action(self, request):
        """Perform bulk actions on notifications"""
        serializer = BulkNotificationSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        
        notification_ids = serializer.validated_data['notification_ids']
        action_type = serializer.validated_data['action']
        
        notifications = Notification.objects.filter(
            id__in=notification_ids,
            user=request.user
        )
        
        if action_type == 'mark_read':
            count = notifications.update(is_read=True, read_at=timezone.now())
        elif action_type == 'mark_unread':
            count = notifications.update(is_read=False, read_at=None)
        elif action_type == 'delete':
            count = notifications.count()
            notifications.delete()
        
        return Response({
            'status': 'success',
            'action': action_type,
            'affected_count': count
        })


class FCMDeviceViewSet(viewsets.ModelViewSet):
    serializer_class = FCMDeviceSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):

        return FCMDevice.objects.filter(user=self.request.user)
    
    def perform_create(self, serializer):

        device_token = serializer.validated_data['device_token']
        device_type = serializer.validated_data.get('device_type', 'web')
        device_name = serializer.validated_data.get('device_name')
        
        device = firebase_service.register_device(
            user=self.request.user,
            device_token=device_token,
            device_type=device_type,
            device_name=device_name
        )
        
        if not device:
            return Response(
                {'error': 'Failed to register device'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        return device
    
    @swagger_auto_schema(
        method='post',
        operation_description="Validate FCM device token",
        responses={200: "Token validation result"}
    )
    @action(detail=True, methods=['post'])
    def validate_token(self, request, pk=None):
        device = self.get_object()
        is_valid = firebase_service.validate_token(device.device_token)
        
        if not is_valid:
            device.is_active = False
            device.save()
        
        return Response({
            'is_valid': is_valid,
            'device_id': device.id
        })
    
    @swagger_auto_schema(
        method='post',
        operation_description="Subscribe device to Firebase topic",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'topic': openapi.Schema(type=openapi.TYPE_STRING, description='Firebase topic name')
            },
            required=['topic']
        ),
        responses={200: "Subscription result"}
    )
    @action(detail=True, methods=['post'])
    def subscribe_topic(self, request, pk=None):
        device = self.get_object()
        topic = request.data.get('topic')
        
        if not topic:
            return Response(
                {'error': 'Topic is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        response = firebase_service.subscribe_to_topic(device.device_token, topic)
        
        return Response({
            'status': 'success' if response else 'failed',
            'topic': topic,
            'device_id': device.id
        })
    
    @swagger_auto_schema(
        method='post',
        operation_description="Unsubscribe device from Firebase topic",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'topic': openapi.Schema(type=openapi.TYPE_STRING, description='Firebase topic name')
            },
            required=['topic']
        ),
        responses={200: "Unsubscription result"}
    )
    @action(detail=True, methods=['post'])
    def unsubscribe_topic(self, request, pk=None):
        """Unsubscribe device from Firebase topic"""
        device = self.get_object()
        topic = request.data.get('topic')
        
        if not topic:
            return Response(
                {'error': 'Topic is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        response = firebase_service.unsubscribe_from_topic(device.device_token, topic)
        
        return Response({
            'status': 'success' if response else 'failed',
            'topic': topic,
            'device_id': device.id
        })


class NotificationTemplateViewSet(viewsets.ModelViewSet):
    """ViewSet for managing notification templates"""
    serializer_class = NotificationTemplateSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = NotificationTemplate.objects.filter(is_active=True)
    
    @swagger_auto_schema(
        method='post',
        operation_description="Preview template with context",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'context': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    description='Context variables for template rendering'
                )
            }
        ),
        responses={200: "Rendered template"}
    )
    @action(detail=True, methods=['post'])
    def preview(self, request, pk=None):
        """Preview template with context variables"""
        template = self.get_object()
        context = request.data.get('context', {})
        
        try:
            title, message = template.render(context)
            return Response({
                'title': title,
                'message': message,
                'notification_type': template.notification_type
            })
        except Exception as e:
            return Response(
                {'error': f'Template rendering failed: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )


class NotificationAPIViewSet(viewsets.ViewSet):
    """ViewSet for notification management APIs"""
    permission_classes = [permissions.IsAuthenticated]
    
    @swagger_auto_schema(
        method='post',
        request_body=SendNotificationSerializer,
        operation_description="Send push notification to users or topic",
        responses={201: "Notification sent successfully"}
    )
    @action(detail=False, methods=['post'])
    def send_notification(self, request):
        """Send push notification to users or Firebase topic"""
        serializer = SendNotificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        
        # Use template if provided
        if 'template' in data:
            template = data['template']
            context = data.get('template_context', {})
            title, message = template.render(context)
            notification_type = template.notification_type
        else:
            title = data['title']
            message = data['message']
            notification_type = data.get('notification_type', 'info')
        
        action_url = data.get('action_url')
        extra_data = data.get('extra_data', {})
        
        results = []
        
        # Send to topic if provided
        if 'topic' in data:
            topic = data['topic']
            response = firebase_service.send_notification_to_topic(
                topic=topic,
                title=title,
                message=message,
                notification_type=notification_type,
                action_url=action_url,
                extra_data=extra_data
            )
            results.append({
                'type': 'topic',
                'target': topic,
                'status': 'success' if response else 'failed'
            })
        
        # Send to individual users
        users = []
        
        # Get users by email
        if 'user_emails' in data:
            users.extend(User.objects.filter(email__in=data['user_emails']))
        
        # Get users by ID
        if 'user_ids' in data:
            users.extend(User.objects.filter(id__in=data['user_ids']))
        
        # Send to each user
        for user in users:
            notification = firebase_service.send_notification_to_user(
                user=user,
                title=title,
                message=message,
                notification_type=notification_type,
                action_url=action_url,
                extra_data=extra_data
            )
            results.append({
                'type': 'user',
                'target': user.email,
                'status': 'success' if notification else 'failed',
                'notification_id': str(notification.id) if notification else None
            })
        
        return Response({
            'status': 'completed',
            'results': results,
            'total_sent': len([r for r in results if r['status'] == 'success'])
        }, status=status.HTTP_201_CREATED)
    
    @swagger_auto_schema(
        method='post',
        operation_description="Test push notification to current user",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'title': openapi.Schema(type=openapi.TYPE_STRING, default='Test Notification'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, default='This is a test notification')
            }
        ),
        responses={200: "Test notification sent"}
    )
    @action(detail=False, methods=['post'])
    def test_notification(self, request):
        """Send test notification to current user"""
        title = request.data.get('title', 'Test Notification')
        message = request.data.get('message', 'This is a test notification from Firebase')
        
        notification = firebase_service.send_notification_to_user(
            user=request.user,
            title=title,
            message=message,
            notification_type='info',
            extra_data={'test': True}
        )
        
        return Response({
            'status': 'success' if notification else 'failed',
            'notification_id': str(notification.id) if notification else None,
            'message': 'Test notification sent to your devices'
        })
