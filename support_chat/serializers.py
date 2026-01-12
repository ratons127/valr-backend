from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import SupportChat, ChatMessage

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()
    senderType = serializers.CharField(source='role', read_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email',  'first_name', 'last_name', 'role', 'senderType']

    def get_username(self, obj):
        # Generate username from email since CustomUser doesn't have username field
        return obj.email.split('@')[0] if obj.email else ''




class SupportChatSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    admin_user = UserSerializer(read_only=True)
    full_name = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()
    
    class Meta:
        model = SupportChat
        fields = [
            'id', 'websocket_chat_id', 'user', 'admin_user', 
            'status', 'subject', 'created_at', 'updated_at', 
            'last_message_at', 'full_name', 'image_url'
        ]

    def get_full_name(self, obj):
        profile = getattr(obj.user, 'user_profile', None)
        return profile.name if profile and profile.name else ''

    def get_image_url(self, obj):
        profile = getattr(obj.user, 'user_profile', None)
        if profile and getattr(profile, 'image', None):
            try:
                return profile.image.url
            except (ValueError, FileNotFoundError, AttributeError):
                return ''
        return ''

class ChatMessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.SerializerMethodField(read_only=True)
    sender_name = serializers.SerializerMethodField(read_only=True)
    sender_type = serializers.SerializerMethodField(read_only=True)
    image_url = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = ChatMessage
        fields = [
            'id', 'content', 'sender', 'sender_name', 'support_chat', 'sender_id', 'message_type', 'sender_type', 
            'websocket_message_id', 'timestamp', 'is_read', 'image_url'
        ]

    def get_sender_id(self, obj):
        return obj.sender.id if obj.sender else None

    def get_sender_type(self, obj):
        return obj.sender.role if obj.sender else 'admin'

    def get_image_url(self, obj):
        if obj.sender is None:
            return ''
        profile = getattr(obj.sender, 'user_profile', None)
        if profile and getattr(profile, 'image', None):
            try:
                return profile.image.url
            except (ValueError, FileNotFoundError, AttributeError):
                return ''
        return ''
    
    def get_sender_name(self, obj):
        return getattr(obj.sender, 'email', '').split('@')[0] if getattr(obj.sender, 'email', None) else 'bot'

