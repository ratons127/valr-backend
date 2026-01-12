import json
import firebase_admin
from firebase_admin import credentials, messaging
from django.conf import settings
from django.utils import timezone
from django.contrib.auth import get_user_model
from .models import Notification, FCMDevice
import logging

logger = logging.getLogger(__name__)

User = get_user_model()


class FirebaseNotificationService:
    """Firebase Cloud Messaging notification service"""
    
    def __init__(self):
        self._initialize_firebase()
    
    def _initialize_firebase(self):
        """Initialize Firebase Admin SDK"""
        try:
            # Check if Firebase is already initialized
            firebase_admin.get_app()
            logger.info("Firebase already initialized")
        except ValueError:
            # Initialize Firebase with service account
            try:
                # Load Firebase service account key
                service_account_path = getattr(settings, 'FIREBASE_SERVICE_ACCOUNT_KEY', None)
                if service_account_path:
                    cred = credentials.Certificate(service_account_path)
                else:
                    # Alternative: Use environment variable or direct JSON
                    service_account_info = getattr(settings, 'FIREBASE_SERVICE_ACCOUNT_INFO', None)
                    if service_account_info:
                        cred = credentials.Certificate(service_account_info)
                    else:
                        raise ValueError("Firebase service account not configured")
                
                firebase_admin.initialize_app(cred)
                logger.info("Firebase initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Firebase: {e}")
                raise
    
    def register_device(self, user, device_token, device_type='web', device_name=None):
        """Register FCM device token for user"""
        try:
            device, created = FCMDevice.objects.get_or_create(
                user=user,
                device_token=device_token,
                defaults={
                    'device_type': device_type,
                    'device_name': device_name or f"{device_type.title()} Device",
                    'is_active': True
                }
            )
            
            if not created:
                # Update existing device
                device.device_type = device_type
                device.device_name = device_name or device.device_name
                device.is_active = True
                device.save()
            
            logger.info(f"Device registered for user {user.email}: {device_token[:20]}...")
            return device
        except Exception as e:
            logger.error(f"Failed to register device: {e}")
            return None
    
    def unregister_device(self, user, device_token):
        """Unregister FCM device token"""
        try:
            FCMDevice.objects.filter(
                user=user,
                device_token=device_token
            ).update(is_active=False)
            logger.info(f"Device unregistered for user {user.email}")
            return True
        except Exception as e:
            logger.error(f"Failed to unregister device: {e}")
            return False
    
    def send_notification_to_user(self, user, title, message, notification_type='info', 
                                action_url=None, extra_data=None):
        """Send push notification to all user's devices"""
        try:
            # Create notification record
            notification = Notification.objects.create(
                user=user,
                title=title,
                message=message,
                notification_type=notification_type,
                action_url=action_url,
                extra_data=extra_data or {}
            )
            
            # Get all active devices for user
            devices = FCMDevice.objects.filter(user=user, is_active=True)
            
            if not devices.exists():
                logger.warning(f"No active devices found for user {user.email}")
                return notification
            
            # Send to multiple devices
            tokens = [device.device_token for device in devices]
            
            # Prepare FCM message
            fcm_message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title=title,
                    body=message
                ),
                data={
                    'notification_id': str(notification.id),
                    'notification_type': notification_type,
                    'action_url': action_url or '',
                    'extra_data': json.dumps(extra_data or {})
                },
                tokens=tokens,
                android=messaging.AndroidConfig(
                    notification=messaging.AndroidNotification(
                        icon='ic_notification',
                        color='#1976D2',
                        sound='default'
                    ),
                    priority='high'
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            alert=messaging.ApsAlert(
                                title=title,
                                body=message
                            ),
                            badge=1,
                            sound='default'
                        )
                    )
                ),
                webpush=messaging.WebpushConfig(
                    notification=messaging.WebpushNotification(
                        title=title,
                        body=message,
                        icon='/static/images/notification-icon.png'
                    ),
                    fcm_options=messaging.WebpushFCMOptions(
                        link=action_url or '/'
                    )
                )
            )
            
            # Send notification
            response = messaging.send_multicast(fcm_message)
            
            # Update notification record
            notification.is_push_sent = True
            notification.push_sent_at = timezone.now()
            notification.fcm_message_id = f"multicast_{response.success_count}_{response.failure_count}"
            notification.save()
            
            # Handle failed tokens
            if response.failure_count > 0:
                self._handle_failed_tokens(tokens, response.responses, devices)
            
            logger.info(f"Notification sent to {response.success_count}/{len(tokens)} devices for user {user.email}")
            return notification
            
        except Exception as e:
            logger.error(f"Failed to send notification to user {user.email}: {e}")
            return None
    
    def send_notification_to_topic(self, topic, title, message, notification_type='info',
                                 action_url=None, extra_data=None):
        """Send notification to a Firebase topic"""
        try:
            # Prepare FCM message
            fcm_message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=message
                ),
                data={
                    'notification_type': notification_type,
                    'action_url': action_url or '',
                    'extra_data': json.dumps(extra_data or {})
                },
                topic=topic,
                android=messaging.AndroidConfig(
                    notification=messaging.AndroidNotification(
                        icon='ic_notification',
                        color='#1976D2',
                        sound='default'
                    ),
                    priority='high'
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            alert=messaging.ApsAlert(
                                title=title,
                                body=message
                            ),
                            badge=1,
                            sound='default'
                        )
                    )
                ),
                webpush=messaging.WebpushConfig(
                    notification=messaging.WebpushNotification(
                        title=title,
                        body=message,
                        icon='/static/images/notification-icon.png'
                    ),
                    fcm_options=messaging.WebpushFCMOptions(
                        link=action_url or '/'
                    )
                )
            )
            
            # Send notification
            response = messaging.send(fcm_message)
            
            logger.info(f"Notification sent to topic '{topic}': {response}")
            return response
            
        except Exception as e:
            logger.error(f"Failed to send notification to topic '{topic}': {e}")
            return None
    
    def subscribe_to_topic(self, device_tokens, topic):
        """Subscribe device tokens to a Firebase topic"""
        try:
            if isinstance(device_tokens, str):
                device_tokens = [device_tokens]
            
            response = messaging.subscribe_to_topic(device_tokens, topic)
            logger.info(f"Subscribed {response.success_count} devices to topic '{topic}'")
            return response
        except Exception as e:
            logger.error(f"Failed to subscribe to topic '{topic}': {e}")
            return None
    
    def unsubscribe_from_topic(self, device_tokens, topic):
        """Unsubscribe device tokens from a Firebase topic"""
        try:
            if isinstance(device_tokens, str):
                device_tokens = [device_tokens]
            
            response = messaging.unsubscribe_from_topic(device_tokens, topic)
            logger.info(f"Unsubscribed {response.success_count} devices from topic '{topic}'")
            return response
        except Exception as e:
            logger.error(f"Failed to unsubscribe from topic '{topic}': {e}")
            return None
    
    def _handle_failed_tokens(self, tokens, responses, devices):
        """Handle failed FCM tokens by deactivating them"""
        try:
            for i, response in enumerate(responses):
                if not response.success:
                    token = tokens[i]
                    error_code = response.exception.code if response.exception else 'unknown'
                    
                    # Deactivate token if it's invalid or unregistered
                    if error_code in ['INVALID_ARGUMENT', 'UNREGISTERED']:
                        FCMDevice.objects.filter(device_token=token).update(is_active=False)
                        logger.warning(f"Deactivated invalid token: {token[:20]}... (Error: {error_code})")
                    
        except Exception as e:
            logger.error(f"Failed to handle failed tokens: {e}")
    
    def get_user_devices(self, user):
        """Get all active devices for user"""
        return FCMDevice.objects.filter(user=user, is_active=True)
    
    def validate_token(self, token):
        """Validate FCM token"""
        try:
            # Try to send a dry run message
            message = messaging.Message(
                data={'test': 'true'},
                token=token
            )
            messaging.send(message, dry_run=True)
            return True
        except Exception as e:
            logger.warning(f"Invalid FCM token: {e}")
            return False


# Singleton instance
firebase_service = FirebaseNotificationService()