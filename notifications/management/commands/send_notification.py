from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from notifications.models import NotificationTemplate
from notifications.firebase_service import firebase_service
import json

User = get_user_model()


class Command(BaseCommand):
    help = 'Send push notifications to users via command line'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--users',
            nargs='+',
            help='User emails to send notification to'
        )
        parser.add_argument(
            '--all-users',
            action='store_true',
            help='Send to all active users'
        )
        parser.add_argument(
            '--topic',
            type=str,
            help='Firebase topic to send notification to'
        )
        parser.add_argument(
            '--title',
            type=str,
            required=True,
            help='Notification title'
        )
        parser.add_argument(
            '--message',
            type=str,
            required=True,
            help='Notification message'
        )
        parser.add_argument(
            '--type',
            type=str,
            default='info',
            choices=['info', 'success', 'warning', 'error', 'message', 'subscription', 'pdf_ready', 'support_chat'],
            help='Notification type'
        )
        parser.add_argument(
            '--action-url',
            type=str,
            help='Action URL for notification'
        )
        parser.add_argument(
            '--extra-data',
            type=str,
            help='Extra data as JSON string'
        )
        parser.add_argument(
            '--template',
            type=str,
            help='Use notification template'
        )
        parser.add_argument(
            '--template-context',
            type=str,
            help='Template context as JSON string'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be sent without actually sending'
        )
    
    def handle(self, *args, **options):
        # Parse extra data
        extra_data = {}
        if options['extra_data']:
            try:
                extra_data = json.loads(options['extra_data'])
            except json.JSONDecodeError:
                self.stdout.write(
                    self.style.ERROR('Invalid JSON in extra-data')
                )
                return
        
        # Handle template
        title = options['title']
        message = options['message']
        notification_type = options['type']
        
        if options['template']:
            try:
                template = NotificationTemplate.objects.get(
                    name=options['template'],
                    is_active=True
                )
                
                context = {}
                if options['template_context']:
                    try:
                        context = json.loads(options['template_context'])
                    except json.JSONDecodeError:
                        self.stdout.write(
                            self.style.ERROR('Invalid JSON in template-context')
                        )
                        return
                
                title, message = template.render(context)
                notification_type = template.notification_type
                
                self.stdout.write(
                    self.style.SUCCESS(f'Using template: {template.name}')
                )
                
            except NotificationTemplate.DoesNotExist:
                self.stdout.write(
                    self.style.ERROR(f'Template "{options["template"]}" not found')
                )
                return
        
        # Show what will be sent
        self.stdout.write(f'Title: {title}')
        self.stdout.write(f'Message: {message}')
        self.stdout.write(f'Type: {notification_type}')
        if options['action_url']:
            self.stdout.write(f'Action URL: {options["action_url"]}')
        if extra_data:
            self.stdout.write(f'Extra Data: {extra_data}')
        
        if options['dry_run']:
            self.stdout.write(
                self.style.WARNING('DRY RUN - No notifications were sent')
            )
            return
        
        sent_count = 0
        failed_count = 0
        
        # Send to topic
        if options['topic']:
            self.stdout.write(f'Sending to topic: {options["topic"]}')
            
            try:
                response = firebase_service.send_notification_to_topic(
                    topic=options['topic'],
                    title=title,
                    message=message,
                    notification_type=notification_type,
                    action_url=options['action_url'],
                    extra_data=extra_data
                )
                
                if response:
                    self.stdout.write(
                        self.style.SUCCESS(f'Sent to topic: {options["topic"]}')
                    )
                    sent_count += 1
                else:
                    self.stdout.write(
                        self.style.ERROR(f'Failed to send to topic: {options["topic"]}')
                    )
                    failed_count += 1
                    
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error sending to topic: {e}')
                )
                failed_count += 1
        
        # Send to users
        users = []
        
        if options['all_users']:
            users = User.objects.filter(is_active=True)
            self.stdout.write(f'Sending to all {users.count()} active users')
            
        elif options['users']:
            users = User.objects.filter(email__in=options['users'])
            missing_emails = set(options['users']) - set(users.values_list('email', flat=True))
            
            if missing_emails:
                self.stdout.write(
                    self.style.WARNING(f'Users not found: {", ".join(missing_emails)}')
                )
            
            self.stdout.write(f'Sending to {users.count()} users')
        
        # Send notifications to users
        for user in users:
            try:
                notification = firebase_service.send_notification_to_user(
                    user=user,
                    title=title,
                    message=message,
                    notification_type=notification_type,
                    action_url=options['action_url'],
                    extra_data=extra_data
                )
                
                if notification:
                    self.stdout.write(f'✓ Sent to {user.email}')
                    sent_count += 1
                else:
                    self.stdout.write(f'✗ Failed to send to {user.email}')
                    failed_count += 1
                    
            except Exception as e:
                self.stdout.write(f'✗ Error sending to {user.email}: {e}')
                failed_count += 1
        
        # Summary
        self.stdout.write('')
        self.stdout.write(
            self.style.SUCCESS(f'Successfully sent: {sent_count}')
        )
        if failed_count > 0:
            self.stdout.write(
                self.style.ERROR(f'Failed to send: {failed_count}')
            )
        
        self.stdout.write(
            self.style.SUCCESS(f'Total notifications processed: {sent_count + failed_count}')
        )