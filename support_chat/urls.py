from django.urls import path
from . import views

urlpatterns = [
    path('start/', views.start_support_chat, name='support_chat'),
    path('admin/chat/request/list/', views.admin_request_chat_list, name='admin_request_chat_list'),
    path('admin/chat/list/', views.admin_get_all_chats, name='admin_chat_list'),
    path('admin/chat/approve/', views.admin_chat_approved, name='admin_chat_approved'),
    path('message/send/', views.send_message, name='send_message'),
    path('message/list/<str:chat_id>/', views.get_chat_messages, name='get_chat_messages'),
    path('user/chat/list/', views.get_user_chats, name='get_user_chats'),
    path('admin/chat/close/', views.close_chat, name='close_chat'),
    path('websocket_test/', views.websocket_test, name='websocket_test'),
    path('user/get/support/chat-id/', views.get_user_support_chat_id, name='get_user_support_chat_id')
]
