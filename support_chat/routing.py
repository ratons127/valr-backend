from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/support-chat/(?P<chat_id>[0-9a-f-]+)/$', consumers.SupportChatConsumer.as_asgi()),
    re_path(r'ws/bot-support-chat/(?P<chat_id>[0-9a-f-]+)/$', consumers.SupportChatConsumer.as_asgi()),

    re_path(r'ws/admin/chat-list/$', consumers.AdminChatListConsumer.as_asgi()),
]