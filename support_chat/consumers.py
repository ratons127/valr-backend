import json
import uuid
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.utils import timezone

from authentications.models import UserProfile
from support_chat.vac_bot.chain import ask
from .models import SupportChat, ChatMessage
from .serializers import ChatMessageSerializer, SupportChatSerializer
import logging
import websockets
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

logger = logging.getLogger(__name__)
User = get_user_model()



class SupportChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        """Handle WebSocket connection"""
        self.user = self.scope["user"]
        self.chat_id = self.scope['url_route']['kwargs']['chat_id']
        self.chat_group_name = f'support_chat_{self.chat_id}'

        logger.debug(f"WS connect attempt - path={self.scope.get('path')} user={getattr(self.user, 'id', None)} anonymous={self.user.is_anonymous} chat_id={self.chat_id}")

        if self.user.is_anonymous:
            logger.info(f"Rejecting anonymous websocket connection for chat {self.chat_id}")
            await self.close(code=4001)
            return

        try:
            has_access = await self.check_chat_access()
            logger.info(f"check_chat_access result: {has_access} for user {getattr(self.user, 'id', None)} chat {self.chat_id}")
        except Exception as e:
            logger.exception(f"Error while checking access for chat {self.chat_id}: {str(e)}")
            await self.close(code=1011)
            return

        if not has_access:
            logger.info(f"User {getattr(self.user, 'id', None)} has no access to chat {self.chat_id}; closing connection")
            await self.close(code=4003)
            return
         
        await self.channel_layer.group_add(
            self.chat_group_name,
            self.channel_name
        )
        logger.debug(f"Added channel {self.channel_name} to group {self.chat_group_name}")
        

        try:
            await self.accept()
        except RuntimeError as e:
            msg = str(e)
            if 'websocket.accept' in msg or 'Expected ASGI message' in msg:
                logger.warning(f"WebSocket accept skipped: {msg}")
            else:
                raise
        
        logger.debug(f"WebSocket accepted for user={getattr(self.user, 'id', None)} chat={self.chat_id}")

        try:
            messages = await self.chat_message_list()
            logger.info(f"chat_message_list returned {len(messages) if messages else 0} messages")
            await self.send(text_data=json.dumps({
            'type': 'chat_history',
            'messages': messages
            }))
            logger.debug(f"Sent chat history for chat {self.chat_id} to user {getattr(self.user, 'id', None)} (count={len(messages)})")
        except Exception as e:
            exc_name = e.__class__.__name__
            logger.exception(f"Failed to send chat history on connect - {exc_name}: {str(e)}")
            if exc_name in ('ConnectionClosedError', 'ClientDisconnected', 'ConnectionClosed'):
                logger.info(f"Client disconnected before server could send chat history (chat={self.chat_id})")
                return
            try:
                await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Could not load chat history'
                }))
            except Exception:
                logger.exception('Failed to send chat history error after initial failure')
        
        try:
            await self.send(text_data=json.dumps({
                'type': 'connection_established',
                'message': 'Connected to support chat',
                'chat_id': self.chat_id,
                'user_id': self.user.id
            }))
            logger.debug(f"Sent connection_established for chat {self.chat_id} user {getattr(self.user, 'id', None)}")
        except Exception:
            logger.exception('Failed to send connection_established message')
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        try:
            logger.debug(f"WS disconnect - chat_id={getattr(self, 'chat_id', None)} user={getattr(self.scope.get('user', None), 'id', None)} close_code={close_code}")
        except Exception:
            logger.exception('Failed to log disconnect info')

        if hasattr(self, 'chat_group_name'):
            try:
                await self.channel_layer.group_discard(
                    self.chat_group_name,
                    self.channel_name
                )
            except Exception:
                logger.exception('Error discarding group on disconnect')
    




    async def receive(self, text_data):
        """Handle messages from WebSocket"""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type', 'chat_message')
            
            if message_type == 'chat_message':
                sw = await self.chat_with_bot()
                text_data_json['chat_with_bot'] = sw
                await self.handle_chat_message(text_data_json)
            elif message_type == 'typing_indicator':
                await self.handle_typing_indicator(text_data_json)
            elif message_type == 'mark_as_read':
                await self.handle_mark_as_read(text_data_json)
            elif message_type == 'close_chat':
                await self.handle_close_chat(text_data_json)
            
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON format'
            }))
        except Exception as e:
            logger.error(f"Error in receive: {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Internal server error'
            }))
    



    async def handle_chat_message(self, data):
        """Handle chat message"""
        message_content = data.get('message', '')
        msg_type = data.get('message_type', 'text')
        chat_with_bot = data.get('chat_with_bot', False)
        
        if not message_content:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Message content is required'
            }))
            return
 
        try:
            message = await self.save_message(message_content, msg_type, sender_type="user")
        except Exception as e:
            logger.exception("Exception while saving chat message")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Failed to save message',
                'detail': str(e)
            }))
            return

        if not message:
            logger.error(f"Message was not saved for chat {self.chat_id} by user {getattr(self.user, 'id', None)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Message could not be saved'
            }))
            return

        await self.update_chat_timestamp()
        
        await self.channel_layer.group_send(
            self.chat_group_name,
            {
                'type': 'chat_message',
                'message': {
                    'id': message.id,
                    'content': message.content,
                    'message_type': message.message_type,
                    'sender_id': message.sender.id,
                    'sender_name': getattr(message.sender, 'email', '').split('@')[0] if getattr(message.sender, 'email', None) else '',
                    'sender_type': message.sender.role,
                    'timestamp': message.timestamp.isoformat(),
                    'is_read': message.is_read
                }
            }
        )

        try:
            await self.send(text_data=json.dumps({
                'type': 'message_sent',
                'message': {
                    'id': message.id,
                    'websocket_message_id': message.websocket_message_id,
                    'timestamp': message.timestamp.isoformat(),
                    'content': message.content
                }
            }))
        except Exception:
            logger.exception('Failed to send message_sent ack to sender')
        
        if chat_with_bot:
            print("Handling bot message", data)
            await self.handle_bot_message(data)
            return
        


    async def handle_bot_message(self, data):
        """Handle chat message"""
        message_content = data.get('message', '')
        msg_type = data.get('message_type', 'text')

        print("Asking bot:", message_content, "chat_id: ", self.chat_id)
        ai_bot_response = await ask(message_content, self.chat_id)
        print("Bot response:", ai_bot_response)
        
        if not ai_bot_response:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Bot response is empty'
            }))
            return
        try:
            if ai_bot_response["answer"] is None or ai_bot_response["answer"] == "None" or message_content == 'transfer_to_human' or ai_bot_response["answer"]  == "transferring_you_to_a_live_agent_now": # or message_content == 'transfer_to_human' --> do not production 
                print("Switching to human support for chat:", self.chat_id)
                ai_bot_response["answer"] = "I'm transferring you to a human live support agent. Please wait..."
                await self.switch_to_user_support()
            message = await self.save_message(ai_bot_response["answer"], msg_type, sender_type="bot")
        except Exception as e:
            logger.exception("Exception while saving chat message")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Failed to save message',
                'detail': str(e)
            }))
            return

        if not message:
            logger.error(f"Message was not saved for chat {self.chat_id} by Bot")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Message could not be saved'
            }))
            return

        await self.update_chat_timestamp()


        # if ai_bot_response["answer"] is None or ai_bot_response["answer"] == "None":
            # await self.switch_to_user_support()
            # await self.channel_layer.group_send(
            # self.chat_group_name,
            #     {
            #         'type': 'chat_message',
            #         'message': {
            #             'id': message.id,
            #             'content': message.content,
            #             'message_type': message.message_type,
            #             'sender_id': message.sender.id,
            #             'sender_name': getattr(message.sender, 'email', '').split('@')[0] if getattr(message.sender, 'email', None) else '',
            #             'sender_type': message.sender.role,
            #             'timestamp': message.timestamp.isoformat(),
            #             'is_read': message.is_read
            #         }
            #     }
            # )
            # return

        await self.channel_layer.group_send(
            self.chat_group_name,
            {
                'type': 'chat_message',
                'message': {
                    'id': message.id,
                    'content': message.content,
                    'message_type': message.message_type,
                    'sender_id': "bot",
                    'sender_name': 'bot',
                    'sender_type': "admin",
                    'timestamp': message.timestamp.isoformat(),
                    'is_read': message.is_read
                }
            }
        )

    
    async def handle_typing_indicator(self, data):
        """Handle typing indicator"""
        is_typing = data.get('is_typing', False)
 
        await self.channel_layer.group_send(
            self.chat_group_name,
            {
                'type': 'typing_indicator',
                'user_id': self.user.id,
                'user_name': self.user.email.split('@')[0],
                'is_typing': is_typing
            }
        )
    
    async def handle_mark_as_read(self, data):
        """Handle mark messages as read"""
        message_ids = data.get('message_ids', [])
        
        if message_ids:
            await self.mark_messages_as_read(message_ids)
 
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'messages_read',
                    'message_ids': message_ids,
                    'read_by': self.user.id
                }
            )
    
    async def handle_close_chat(self, data):
        """Handle chat closure"""
        if self.user.is_staff:
            await self.close_chat()
            
         
            await self.channel_layer.group_send(
                self.chat_group_name,
                {
                    'type': 'chat_closed',
                    'closed_by': self.user.id,
                    'closed_by_name': self.user.email.split('@')[0],
                    'timestamp': timezone.now().isoformat()
                }
            )
 
    async def chat_message(self, event):
        """Send chat message to WebSocket"""
        message = event['message']
 
        if message['sender_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'chat_message',
                'message': message
            }))
    
    async def typing_indicator(self, event):
        """Send typing indicator to WebSocket"""
 
        if event['user_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'typing_indicator',
                'user_id': event['user_id'],
                'user_name': event['user_name'],
                'is_typing': event['is_typing']
            }))
    
    async def messages_read(self, event):
        """Send read receipt to WebSocket"""
        if event['read_by'] != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'messages_read',
                'message_ids': event['message_ids'],
                'read_by': event['read_by']
            }))
    
    async def chat_closed(self, event):
        """Send chat closure notification"""
        await self.send(text_data=json.dumps({
            'type': 'chat_closed',
            'closed_by': event['closed_by'],
            'closed_by_name': event.get('closed_by_name', ''),
            'timestamp': event['timestamp']
        }))
    
    @database_sync_to_async
    def chat_with_bot(self):
        try:
            chat = SupportChat.objects.get(websocket_chat_id=self.chat_id)
            return chat.chat_with_bot
        except SupportChat.DoesNotExist:
            return False

    @database_sync_to_async
    def switch_to_user_support(self):
        try:
            chat = SupportChat.objects.get(websocket_chat_id=self.chat_id)
            chat.chat_with_bot = False
            chat.status = 'in_progress'
            chat.save()
            
            try:
                channel_layer = get_channel_layer()
                if channel_layer:
                    last_message = chat.messages.last()
                    chat_data = {
                        'id': chat.id,
                        'websocket_chat_id': chat.websocket_chat_id,
                        'user_name': chat.user.email.split('@')[0] if getattr(chat.user, 'email', None) else '',
                        'user_email': getattr(chat.user, 'email', ''),
                        'subject': chat.subject,
                        'status': chat.status,
                        'created_at': chat.created_at.isoformat() if chat.created_at else None,
                        'last_message_at': chat.last_message_at.isoformat() if chat.last_message_at else None,
                        'last_message': last_message.content if last_message else None,
                        'unread_count': chat.messages.filter(is_read=False).exclude(sender=chat.user).count()
                    }
                    async_to_sync(channel_layer.group_send)(
                        'admin_chat_list',
                        {
                            'type': 'new_chat_created',
                            'chat': chat_data
                        }
                    )
                    logger.info(f"New chat notification sent for chat {chat.websocket_chat_id}")
            except Exception as e:
                logger.error(f"Error sending new chat notification: {e}")

        except SupportChat.DoesNotExist:
            pass

    # Database operations
    @database_sync_to_async
    def check_chat_access(self):
        """Check if user has access to this chat"""
        try:
            chat = SupportChat.objects.get(websocket_chat_id=self.chat_id)
            # Log chat ownership for debugging
            try:
                owner_id = chat.user.id
            except Exception:
                owner_id = None
            user_id = getattr(self.user, 'id', None)
            is_staff = getattr(self.user, 'is_staff', False)
            has_access = chat.user == self.user or is_staff
            logger.debug(f"check_chat_access: chat={self.chat_id} owner_id={owner_id} user_id={user_id} is_staff={is_staff} has_access={has_access}")
            return has_access
        except SupportChat.DoesNotExist:
            logger.warning(f"check_chat_access: chat {self.chat_id} does not exist - returning False")
            return False
        except Exception as e:
            logger.exception(f"check_chat_access: unexpected error for chat {self.chat_id}: {str(e)}")
            return False
    
    @database_sync_to_async
    def save_message(self, content, msg_type, sender_type):
        """Save message to database"""
        try:
            chat = SupportChat.objects.get(websocket_chat_id=self.chat_id)
            sender = None
            try:
                if sender_type == "bot":
                    sender = None 
                else:
                    sender = User.objects.get(pk=self.user.id)
            except Exception:
                sender = None

            message = ChatMessage.objects.create(
                support_chat=chat,
                sender=sender,
                content=content,
                message_type=msg_type,
                websocket_message_id=f"msg_{uuid.uuid4().hex}"
            )
            return message
        except Exception as e:
            logger.exception("Error saving message to DB")
            raise
    
    @database_sync_to_async
    def update_chat_timestamp(self):
        """Update chat last message timestamp"""
        try:
            chat = SupportChat.objects.get(websocket_chat_id=self.chat_id)
            chat.last_message_at = timezone.now()
            chat.save()
        except Exception as e:
            logger.error(f"Error updating chat timestamp: {str(e)}")
    
    @database_sync_to_async
    def mark_messages_as_read(self, message_ids):
        """Mark messages as read"""
        try:
            ChatMessage.objects.filter(
                id__in=message_ids,
                support_chat__websocket_chat_id=self.chat_id
            ).exclude(sender=self.user).update(is_read=True)
        except Exception as e:
            logger.error(f"Error marking messages as read: {str(e)}")
    
    @database_sync_to_async
    def close_chat(self):
        """Close chat"""
        try:
            chat = SupportChat.objects.get(websocket_chat_id=self.chat_id)
            chat.status = 'closed'
            chat.save()
        except Exception as e:
            logger.error(f"Error closing chat: {str(e)}")

    @database_sync_to_async
    def chat_message_list(self):
        """Retrieve chat messages list"""
        try:
            chat = SupportChat.objects.get(websocket_chat_id=self.chat_id)
            messages = chat.messages.all()
            serializer = ChatMessageSerializer(messages, many=True)
            return serializer.data
        except Exception as e:
            logger.error(f"Error retrieving chat messages: {str(e)}")
            return []


class AdminChatListConsumer(AsyncWebsocketConsumer):    
    async def connect(self):
        """Handle WebSocket connection"""
        self.user = self.scope["user"]
        
        if self.user.is_anonymous:  
            await self.close()
            return
        self.group_name = 'admin_chat_list'
 
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        
        await self.accept()

        active_chats = await self.get_active_chats()
        await self.send(text_data=json.dumps({
            'type': 'active_chats',
            'chats': active_chats
        }))

        new_chats = await self.get_admin_request_chat()
        await self.send(text_data=json.dumps({
            'type': 'new_chats',
            'chats': new_chats
        }))
    
    async def disconnect(self, close_code):
        # Only try to leave group if group_name exists
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )
    
    async def receive(self, text_data):
        """Handle messages from WebSocket"""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type')
            
            if message_type == 'join_chat':
                chat_id = text_data_json.get('chat_id')
                await self.join_specific_chat(chat_id)
            elif message_type == 'refresh_list':
                new_chats = await self.get_admin_request_chat()
                await self.send(text_data=json.dumps({
                    'type': 'active_chats',
                    'chats': active_chats
                }))
                active_chats = await self.get_active_chats()
                await self.send(text_data=json.dumps({
                    'type': 'new_chats',
                    'chats': new_chats
                }))
                
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON format'
            }))
    
    async def new_chat_created(self, event):
        """Handle new chat creation notification"""
        await self.send(text_data=json.dumps({
            'type': 'new_chat_created',
            'chat': event['chat']
        }))
    
    async def chat_updated(self, event):
        """Handle chat update notification"""
        await self.send(text_data=json.dumps({
            'type': 'chat_updated',
            'chat': event['chat']
        }))
    
    async def new_message_notification(self, event):
        """Handle new message notification"""
        await self.send(text_data=json.dumps({
            'type': 'new_message',
            'chat_id': event['chat_id'],
            'message': event['message'],
            'sender_name': event['sender_name']
        }))
    
    async def chat_status_changed(self, event):
        """Handle chat status change notification"""
        await self.send(text_data=json.dumps({
            'type': 'status_changed',
            'chat_id': event['chat_id'],
            'status': event['status'],
            'admin_name': event.get('admin_name')
        }))
    
    async def refresh_chat_list(self, event):
        """Force refresh chat list"""
        active_chats = await self.get_active_chats()
        await self.send(text_data=json.dumps({
            'type': 'active_chats',
            'chats': active_chats,
            'refresh': True
        }))
    
    async def chat_closed(self, event):
        """Handle chat closure notification from support_chat group"""
        await self.send(text_data=json.dumps({
            'type': 'chat_closed',
            'chat_id': event.get('chat_id'),
            'closed_by': event.get('closed_by'),
            'closed_by_name': event.get('closed_by_name', ''),
            'timestamp': event.get('timestamp')
        }))
        
        # Refresh chat list to remove closed chat
        active_chats = await self.get_active_chats()
        await self.send(text_data=json.dumps({
            'type': 'active_chats',
            'chats': active_chats,
            'refresh': True
        }))

    @database_sync_to_async
    def get_active_chats(self):
        """Get list of active support chats"""
        try:
            from django.db.models import Q
            
            # Get all open chats (assigned to current admin)
            chats = SupportChat.objects.filter(
                chat_with_bot=False,
                status__in=['open']
            ).filter(
                Q(admin_user=self.user)
            ).distinct()
            
            chat_list = []
            
            for chat in chats:
                try:
                    last_message = chat.messages.last()
                    profile = UserProfile.objects.get(user=chat.user)
                    image_url = profile.image.url if profile.image else ''
                    chat_data = {
                        'id': chat.id,
                        'websocket_chat_id': chat.websocket_chat_id,
                        'user_name': chat.user.username,
                        'first_name': chat.user.first_name,
                        'last_name': chat.user.last_name,
                        'full_name': profile.name,
                        'image_url': image_url,
                        'user_email': getattr(chat.user, 'email', ''),
                        'subject': chat.subject,
                        'status': chat.status,
                        'created_at': chat.created_at.isoformat() if chat.created_at else None,
                        'last_message_at': chat.last_message_at.isoformat() if chat.last_message_at else None,
                        'last_message': last_message.content if last_message else None,
                        'unread_count': chat.messages.filter(is_read=False).exclude(sender=chat.user).count(),
                        'assigned_to': chat.admin_user.email if chat.admin_user else None,
                        'is_unassigned': chat.admin_user is None
                    }
                    chat_list.append(chat_data)
                except UserProfile.DoesNotExist:
                    logger.warning(f"UserProfile not found for user {chat.user.id}")
                    continue
                except Exception as e:
                    logger.error(f"Error processing chat {chat.id}: {str(e)}")
                    continue
            
            return chat_list
        except Exception as e:
            logger.error(f"Error getting active chats: {str(e)}")
            return []
    
    @database_sync_to_async
    def get_admin_request_chat(self):
        """Get list of active support chats"""
        try:
            from django.db.models import Q
            
            # Get all open chats (assigned to current admin)
            chats = SupportChat.objects.filter(
                chat_with_bot=False,
                status__in=['in_progress'],
                admin_user__isnull=True
            )
            
            chat_list = []
            
            for chat in chats:
                try:
                    last_message = chat.messages.last()
                    chat_data = {
                        'id': chat.id,
                        'websocket_chat_id': chat.websocket_chat_id,
                        'user_name': chat.user.email.split('@')[0] if getattr(chat.user, 'email', None) else '',
                        'user_email': getattr(chat.user, 'email', ''),
                        'subject': chat.subject,
                        'status': chat.status,
                        'created_at': chat.created_at.isoformat() if chat.created_at else None,
                        'last_message_at': chat.last_message_at.isoformat() if chat.last_message_at else None,
                        'last_message': last_message.content if last_message else None,
                        'unread_count': chat.messages.filter(is_read=False).exclude(sender=chat.user).count()
                    }
                    chat_list.append(chat_data)
                except UserProfile.DoesNotExist:
                    logger.warning(f"UserProfile not found for user {chat.user.id}")
                    continue
                except Exception as e:
                    logger.error(f"Error processing chat {chat.id}: {str(e)}")
                    continue
            
            return chat_list
        except Exception as e:
            logger.error(f"Error getting active chats: {str(e)}")
            return []



    @database_sync_to_async
    def join_specific_chat(self, chat_id):
        """Assign admin to specific chat"""
        try:
            chat = SupportChat.objects.get(status='open', websocket_chat_id=chat_id, chat_with_bot=False)
            chat.admin_user = self.user
            chat.status = 'in_progress'
            chat.save()
            return True
        except Exception as e:
            logger.error(f"Error joining chat: {str(e)}")
            return False



