from django.db import models
from django.utils import timezone
from django.conf import settings

from authentications.models import CustomUser

# Create your models here.

class SupportChat(models.Model):
    CHAT_STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('closed', 'Closed'),
    ]
    
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='support_chats')
    admin_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='admin_chats')
    websocket_chat_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    status = models.CharField(max_length=20, choices=CHAT_STATUS_CHOICES, default='open')
    subject = models.CharField(max_length=255, blank=True)
    chat_with_bot = models.BooleanField(default=True) # if True, chat is with bot; if False, chat is with human admin
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_message_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-updated_at']
    
    def __str__(self):
        chat_id = self.websocket_chat_id or f"chat_{self.id}"
        return f"Chat {chat_id} - {self.user.email if self.user else 'Chat Bot'}"


class ChatMessage(models.Model):
    MESSAGE_TYPES = [
        ('text', 'Text'),
        ('image', 'Image'),
        ('file', 'File'),
    ]
    
    support_chat = models.ForeignKey(SupportChat, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    message_type = models.CharField(max_length=10, choices=MESSAGE_TYPES, default='text')
    content = models.TextField()
    # Keep firebase_message_id for backward compatibility
    firebase_message_id = models.CharField(max_length=255, blank=True, null=True)
    # Add WebSocket message ID
    websocket_message_id = models.CharField(max_length=255, blank=True, null=True)
    timestamp = models.DateTimeField(default=timezone.now)
    is_read = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['timestamp']
    
    def __str__(self):
        return f"{self.sender.email if self.sender else 'ChatBot'}: {self.content[:50]}..."
