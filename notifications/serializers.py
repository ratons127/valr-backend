from rest_framework import serializers
from .models import Notification, FCMDevice, NotificationTemplate
from django.contrib.auth import get_user_model

User = get_user_model()


class FCMDeviceSerializer(serializers.ModelSerializer):
    """Serializer for FCM device registration"""
    
    class Meta:
        model = FCMDevice
        fields = ['id', 'device_token', 'device_type', 'device_name', 'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']
    
    def create(self, validated_data):
        # Add current user to validated data
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for notifications"""
    user_email = serializers.EmailField(source='user.email', read_only=True)
    time_ago = serializers.SerializerMethodField()
    
    class Meta:
        model = Notification
        fields = [
            'id', 'user_email', 'title', 'message', 'notification_type',
            'action_url', 'extra_data', 'is_read', 'read_at', 
            'created_at', 'updated_at', 'time_ago'
        ]
        read_only_fields = ['id', 'user_email', 'created_at', 'updated_at', 'time_ago']
    
    def get_time_ago(self, obj):
        """Get human readable time ago"""
        from django.utils import timezone
        from datetime import timedelta
        
        now = timezone.now()
        diff = now - obj.created_at
        
        if diff < timedelta(minutes=1):
            return "Just now"
        elif diff < timedelta(hours=1):
            minutes = int(diff.total_seconds() / 60)
            return f"{minutes} minute{'s' if minutes > 1 else ''} ago"
        elif diff < timedelta(days=1):
            hours = int(diff.total_seconds() / 3600)
            return f"{hours} hour{'s' if hours > 1 else ''} ago"
        elif diff < timedelta(days=7):
            days = diff.days
            return f"{days} day{'s' if days > 1 else ''} ago"
        else:
            return obj.created_at.strftime("%b %d, %Y")


class NotificationCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating notifications"""
    user_email = serializers.EmailField(write_only=True, required=False)
    user_id = serializers.IntegerField(write_only=True, required=False)
    send_push = serializers.BooleanField(default=True, write_only=True)
    
    class Meta:
        model = Notification
        fields = [
            'title', 'message', 'notification_type', 'action_url', 
            'extra_data', 'user_email', 'user_id', 'send_push'
        ]
    
    def validate(self, attrs):
        """Validate user identification"""
        user_email = attrs.get('user_email')
        user_id = attrs.get('user_id')
        
        if not user_email and not user_id:
            # Use current user if no user specified
            if hasattr(self.context.get('request'), 'user'):
                return attrs
            else:
                raise serializers.ValidationError("Either user_email or user_id must be provided")
        
        # Validate user exists
        try:
            if user_email:
                user = User.objects.get(email=user_email)
            else:
                user = User.objects.get(id=user_id)
            attrs['user'] = user
        except User.DoesNotExist:
            raise serializers.ValidationError("User not found")
        
        return attrs
    
    def create(self, validated_data):
        """Create notification and optionally send push notification"""
        send_push = validated_data.pop('send_push', True)
        user_email = validated_data.pop('user_email', None)
        user_id = validated_data.pop('user_id', None)
        
        # Get user
        user = validated_data.pop('user', None)
        if not user:
            user = self.context['request'].user
        
        # Create notification
        notification = Notification.objects.create(user=user, **validated_data)
        
        # Send push notification if requested
        if send_push:
            from .firebase_service import firebase_service
            try:
                firebase_service.send_notification_to_user(
                    user=user,
                    title=notification.title,
                    message=notification.message,
                    notification_type=notification.notification_type,
                    action_url=notification.action_url,
                    extra_data=notification.extra_data
                )
            except Exception as e:
                # Log error but don't fail notification creation
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"Failed to send push notification: {e}")
        
        return notification


class NotificationTemplateSerializer(serializers.ModelSerializer):
    """Serializer for notification templates"""
    
    class Meta:
        model = NotificationTemplate
        fields = [
            'id', 'name', 'title_template', 'message_template', 
            'notification_type', 'is_active', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class SendNotificationSerializer(serializers.Serializer):
    """Serializer for sending notifications via API"""
    user_emails = serializers.ListField(
        child=serializers.EmailField(),
        required=False,
        help_text="List of user emails to send notification to"
    )
    user_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="List of user IDs to send notification to"
    )
    topic = serializers.CharField(
        required=False,
        help_text="Firebase topic to send notification to"
    )
    title = serializers.CharField(max_length=255)
    message = serializers.CharField()
    notification_type = serializers.ChoiceField(
        choices=Notification.NOTIFICATION_TYPES,
        default='info'
    )
    action_url = serializers.URLField(required=False)
    extra_data = serializers.JSONField(required=False, default=dict)
    template_name = serializers.CharField(
        required=False,
        help_text="Use notification template instead of manual title/message"
    )
    template_context = serializers.JSONField(
        required=False,
        default=dict,
        help_text="Context variables for template rendering"
    )
    
    def validate(self, attrs):
        """Validate notification target"""
        user_emails = attrs.get('user_emails')
        user_ids = attrs.get('user_ids')
        topic = attrs.get('topic')
        template_name = attrs.get('template_name')
        
        # Must have at least one target
        if not any([user_emails, user_ids, topic]):
            raise serializers.ValidationError(
                "Must provide at least one of: user_emails, user_ids, or topic"
            )
        
        # Validate template if provided
        if template_name:
            try:
                template = NotificationTemplate.objects.get(name=template_name, is_active=True)
                attrs['template'] = template
            except NotificationTemplate.DoesNotExist:
                raise serializers.ValidationError(f"Template '{template_name}' not found or inactive")
        
        return attrs


class BulkNotificationSerializer(serializers.Serializer):
    """Serializer for bulk notification operations"""
    notification_ids = serializers.ListField(
        child=serializers.UUIDField(),
        help_text="List of notification IDs"
    )
    action = serializers.ChoiceField(
        choices=['mark_read', 'mark_unread', 'delete'],
        help_text="Action to perform on notifications"
    )
    
    def validate_notification_ids(self, value):
        """Validate notification IDs belong to current user"""
        if hasattr(self.context.get('request'), 'user'):
            user = self.context['request'].user
            valid_ids = Notification.objects.filter(
                id__in=value,
                user=user
            ).values_list('id', flat=True)
            
            if len(valid_ids) != len(value):
                raise serializers.ValidationError("Some notification IDs are invalid or don't belong to you")
        
        return value