from django.shortcuts import render, get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import get_user_model
from django.utils import timezone


from .models import  SupportChat, ChatMessage
from .serializers import SupportChatSerializer, ChatMessageSerializer
from asgiref.sync import async_to_sync
import json
import uuid
import logging

# Setup logging
logger = logging.getLogger(__name__)

# Safe channel layer import
try:
    from channels.layers import get_channel_layer
    from django.db.models import Q
    channel_layer = get_channel_layer()
except Exception as e:
    logger.warning(f"Channel layer not available: {e}")
    channel_layer = None

User = get_user_model()


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def start_support_chat(request):
    """Start a new WebSocket-based support chat session"""

    try:
        subject = request.data.get('subject', 'General Support')
        
        websocket_chat_id = str(uuid.uuid4())

        existing_chat = SupportChat.objects.filter(
            user=request.user,
            status='open'
        ).first()

        if existing_chat:
            existing_chat.delete()
            logger.info(f"Deleted existing chat for user {request.user.id}")
        support_chat = SupportChat.objects.create(
            user=request.user,
            subject=subject,
            websocket_chat_id=websocket_chat_id,
            status='open',
        )
        
        # Send notification to all admin users
        # if channel_layer:
        #     try:
        #         chat_data = {
        #             'id': support_chat.id,
        #             'websocket_chat_id': support_chat.websocket_chat_id,
        #             'user_name': support_chat.user.email.split('@')[0],
        #             'user_email': support_chat.user.email,
        #             'subject': support_chat.subject,
        #             'status': support_chat.status,
        #             'created_at': support_chat.created_at.isoformat(),
        #             'last_message_at': None,
        #             'last_message': None,
        #             'unread_count': 0
        #         }
                
        #         async_to_sync(channel_layer.group_send)(
        #             'admin_chat_list',
        #             {
        #                 'type': 'new_chat_created',
        #                 'chat': chat_data
        #             }
        #         )
        #         logger.info(f"New chat notification sent for chat {websocket_chat_id}")
        #     except Exception as e:
        #         logger.error(f"Error sending new chat notification: {e}")
    
        serializer = SupportChatSerializer(support_chat)
        return Response({
            'success': True,
            'chat': serializer.data,
            'message': 'Support chat started successfully'
        }, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        logger.error(f"Error starting support chat: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)







@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_message(request):
    """Send a message in WebSocket-based support chat"""
    try:
        chat_id = request.data.get('chat_id')
        message_text = request.data.get('message')
        
        if not chat_id or not message_text:
            return Response({
                'success': False,
                'error': 'chat_id and message are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Get support chat
        try:
            support_chat = SupportChat.objects.get(
                websocket_chat_id=chat_id,
                user=request.user
            )
        except SupportChat.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Chat not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Create message in database
        # Create message using ChatMessage model fields
        chat_message = ChatMessage.objects.create(
            support_chat=support_chat,
            sender=request.user,
            content=message_text,
            message_type='text',
            websocket_message_id=f"msg_{uuid.uuid4().hex}",
            timestamp=timezone.now()
        )
        
        # Update chat last message timestamp
        support_chat.last_message_at = timezone.now()
        support_chat.save()
        
        # Send via WebSocket
        if channel_layer:
            # Build message payload expected by SupportChatConsumer
            message_payload = {
                'id': chat_message.id,
                'content': chat_message.content,
                'message_type': chat_message.message_type,
                'sender_id': request.user.id,
                'sender_name': request.user.email.split('@')[0],
                'sender_type': 'user',
                'timestamp': chat_message.timestamp.isoformat(),
                'is_read': chat_message.is_read
            }

            # Send to chat room with 'message' key so consumer can read event['message']
            async_to_sync(channel_layer.group_send)(
                f'support_chat_{chat_id}',
                {
                    'type': 'chat_message',
                    'message': message_payload
                }
            )
            
            # Send new message notification to admin panel
            async_to_sync(channel_layer.group_send)(
                'admin_chat_list',
                {
                    'type': 'new_message_notification',
                    'chat_id': chat_id,
                    'message': message_text[:100] + '...' if len(message_text) > 100 else message_text,
                    'sender_name': request.user.email.split('@')[0]
                }
            )
            
            # Refresh admin chat list with updated data
            async_to_sync(channel_layer.group_send)(
                'admin_chat_list',
                {
                    'type': 'refresh_chat_list'
                }
            )
        
        serializer = ChatMessageSerializer(chat_message)
        return Response({
            'success': True,
            'message': serializer.data
        }, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        logger.error(f"Error sending message: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_chat_messages(request, chat_id):
    """Get all messages for a WebSocket-based support chat"""
    try:
        # Get support chat
        # Try to find chat where either the user or the admin_user is the current user
        support_chat = SupportChat.objects.filter(
            websocket_chat_id=chat_id
        ).filter(
            Q(user=request.user) | Q(admin_user=request.user)
        ).first()

        if not support_chat:
            return Response({
                'success': False,
                'error': 'Support Chat not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Get messages
        messages = ChatMessage.objects.filter(
            support_chat=support_chat
        ).order_by('timestamp')
        
        
        serializer = ChatMessageSerializer(messages, many=True)
        return Response({
            'success': True,
            'messages': serializer.data,
            'total_messages': messages.count()
        })
        
    except Exception as e:
        logger.error(f"Error getting chat messages: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_chats(request):
    """Get all support chats for the current user"""
    try:
        chats = SupportChat.objects.filter(
            user=request.user
        ).order_by('-created_at')
        
        serializer = SupportChatSerializer(chats, many=True)
        return Response({
            'success': True,
            'chats': serializer.data,
            'total_chats': chats.count()
        })
        
    except Exception as e:
        logger.error(f"Error getting user chats: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def close_chat(request):
    """Close a WebSocket-based support chat"""
    try:
        chat_id = request.data.get('chat_id')
        
        if not chat_id:
            return Response({
                'success': False,
                'error': 'chat_id is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            support_chat = SupportChat.objects.get(
                websocket_chat_id=chat_id,
                user=request.user
            )
        except SupportChat.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Chat not found'
            }, status=status.HTTP_404_NOT_FOUND)
 
        support_chat.status = 'closed'
        support_chat.ended_at = timezone.now()
        support_chat.save()
 
        if channel_layer:
            # Notify users in the chat room
            async_to_sync(channel_layer.group_send)(
                f'support_chat_{chat_id}',
                {
                    'type': 'chat_closed',
                    'closed_by': chat_id,
                    'closed_by_name': request.user.email.split('@')[0],
                    'timestamp': timezone.now().isoformat()
                }
            )
            
            # Notify admins in admin_chat_list to update their active chats list
            if support_chat.admin_user:
                async_to_sync(channel_layer.group_send)(
                    'admin_chat_list',
                    {
                        'type': 'chat_closed',
                        'chat_id': chat_id,
                        'closed_by': chat_id,
                        'closed_by_name': request.user.email.split('@')[0],
                        'timestamp': timezone.now().isoformat()
                    }
                )
                logger.info(f"Chat {chat_id} closed notification sent to admin_chat_list")
            
                # # Force admin chat list to refresh
                # async_to_sync(channel_layer.group_send)(
                #     'admin_chat_list',
                #     {
                #         'type': 'refresh_chat_list'
                #     }
                # )
        
        support_chat.delete()
        return Response({
            'success': True,
            'message': 'Chat closed successfully'
        })
        
    except Exception as e:
        logger.error(f"Error closing chat: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Admin Views


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def admin_request_chat_list(request):
    """Get all support chats for admin"""
    try:     
        chats = SupportChat.objects.filter(status='in_progress', chat_with_bot=False).order_by('-created_at')        
        serializer = SupportChatSerializer(chats, many=True)
        return Response({
            'success': True,
            'chats': serializer.data,
            'total_chats': chats.count()
        })
        
    except Exception as e:
        logger.error(f"Error getting all chats: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def admin_get_all_chats(request):
    try:     
        chats = SupportChat.objects.filter(admin_user= request.user, chat_with_bot=False).order_by('-created_at')        
        serializer = SupportChatSerializer(chats, many=True)
        return Response({
            'success': True,
            'chats': serializer.data,
            'total_chats': chats.count()
        })
        
    except Exception as e:
        logger.error(f"Error getting all chats: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

 




@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_chat_approved(request):
    """ Admin approves a WebSocket-based support chat (not implemented)"""
    try:
        if not request.user.is_staff:
            return Response({
                'success': False,
                'error': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        chat_id = request.data.get('chat_id')
        try:
            support_chat = SupportChat.objects.get(websocket_chat_id=chat_id)
        except SupportChat.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Chat not found'
            }, status=status.HTTP_404_NOT_FOUND)
        if support_chat.chat_with_bot:
            return Response({"success": False, "error": "Cannot approve chat with bot"}, status=status.HTTP_400_BAD_REQUEST)
        
        support_chat.admin_user = request.user
        support_chat.status = 'open'
        support_chat.save()
        # Notify admin websocket listeners so their lists refresh/update
        if channel_layer:
            try:
                chat_data = {
                    'id': support_chat.id,
                    'websocket_chat_id': support_chat.websocket_chat_id,
                    'user_name': support_chat.user.email.split('@')[0],
                    'user_email': support_chat.user.email,
                    'subject': support_chat.subject,
                    'status': support_chat.status,
                    'created_at': support_chat.created_at.isoformat() if support_chat.created_at else None,
                    'last_message_at': support_chat.last_message_at.isoformat() if support_chat.last_message_at else None,
                    'last_message': support_chat.messages.last().content if support_chat.messages.exists() else None,
                    'unread_count': support_chat.messages.filter(is_read=False).exclude(sender=support_chat.user).count()
                }

                # Inform admin list that this chat was updated / approved
                async_to_sync(channel_layer.group_send)(
                    'admin_chat_list',
                    {
                        'type': 'chat_updated',
                        'chat': chat_data
                    }
                )

                # Send a status changed event also
                async_to_sync(channel_layer.group_send)(
                    'admin_chat_list',
                    {
                        'type': 'chat_status_changed',
                        'chat_id': support_chat.websocket_chat_id,
                        'status': support_chat.status,
                        'admin_name': request.user.email.split('@')[0]
                    }
                )

                # Ask admin list clients to refresh their full lists
                async_to_sync(channel_layer.group_send)(
                    'admin_chat_list',
                    {
                        'type': 'refresh_chat_list'
                    }
                )
            except Exception as e:
                logger.exception(f"Failed to notify admin websockets after approval: {e}")

        return Response({
            'success': True,
            'message': 'Chat approved successfully'
        })
    
    except Exception as e:
        logger.error(f"Error in admin chat approved: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




@api_view(['GET'])
def websocket_test(request):
    """Test WebSocket configuration"""
    try:
        websocket_available = channel_layer is not None
        
        response_data = {
            'websocket_available': websocket_available,
            'channel_layer_type': str(type(channel_layer)) if channel_layer else None,
            'message': 'WebSocket support chat is ready!' if websocket_available else 'WebSocket not configured'
        }
        
        if websocket_available:
            # Test sending a message
            try:
                async_to_sync(channel_layer.group_send)(
                    'test_group',
                    {
                        'type': 'test_message',
                        'message': 'WebSocket test successful!'
                    }
                )
                response_data['test_result'] = 'Test message sent successfully'
            except Exception as e:
                response_data['test_result'] = f'Test failed: {str(e)}'
        
        return Response(response_data)
        
    except Exception as e:
        return Response({
            'error': str(e),
            'websocket_available': False
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_support_chat_id(request):
    """Get or create a support chat for the current user"""
    try:
        from django.db.models import Q  # move to top of file

        # ...
        support_chat = SupportChat.objects.filter(
            Q(user=request.user) | Q(admin_user=request.user)
        ).order_by('-created_at').first()
        if not support_chat:
            return Response({
                'success': False,
                'error': 'No support chat found for user'
            }, status=status.HTTP_404_NOT_FOUND)
        
        chat_data = {
                    'id': support_chat.id,
                    'websocket_chat_id': support_chat.websocket_chat_id,
                    'user_name': support_chat.user.email.split('@')[0],
                    'user_email': support_chat.user.email,
                    'subject': support_chat.subject,
                    'status': support_chat.status,
                    'created_at': support_chat.created_at.isoformat(),
                    'last_message_at': None,
                    'last_message': None,
                    'unread_count': 0
                }
                
        return Response({
            'success': True,
            'chat_data': chat_data
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        logger.error(f"Error getting user support chat ID: {str(e)}")
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




