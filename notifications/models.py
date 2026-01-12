from django.db import models
from django.conf import settings
import uuid


class FCMDevice(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='fcm_devices')
    device_token = models.CharField(max_length=255, unique=True)
    device_type = models.CharField(max_length=200, choices=[
        ('android', 'Android'),
        ('ios', 'iOS'),
        ('web', 'Web')
    ], default='web')
    device_name = models.CharField(max_length=100, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('user', 'device_token')
    
    # def __str__(self):
    #     return f"{self.user.email} - {self.device_type} ({self.device_name})"


class Notification(models.Model):
 
    NOTIFICATION_TYPES = [
        ('info', 'Information'),
        ('success', 'Success'),
        ('warning', 'Warning'),
        ('error', 'Error'),
        ('message', 'Message'),
        ('subscription', 'Subscription'),
        ('pdf_ready', 'PDF Ready'),
        ('support_chat', 'Support Chat'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField()
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES, default='info')
    
    # Firebase push notification fields
    fcm_message_id = models.CharField(max_length=255, blank=True, null=True)  # Firebase message ID
    is_push_sent = models.BooleanField(default=False)
    push_sent_at = models.DateTimeField(blank=True, null=True)
    
    # Additional data for custom actions
    action_url = models.URLField(blank=True, null=True)  # Deep link or URL to open
    extra_data = models.JSONField(default=dict, blank=True)  # Custom data
    
    # Status fields
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Notification for {self.user.email} - {self.title}"
    
    def mark_as_read(self):
 
        if not self.is_read:
            from django.utils import timezone
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])


class NotificationTemplate(models.Model): 
    name = models.CharField(max_length=100, unique=True)
    title_template = models.CharField(max_length=255)
    message_template = models.TextField()
    notification_type = models.CharField(max_length=20, choices=Notification.NOTIFICATION_TYPES)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Template: {self.name}"
    
    def render(self, context=None):
 
        context = context or {}
        title = self.title_template.format(**context)
        message = self.message_template.format(**context)
        return title, message
