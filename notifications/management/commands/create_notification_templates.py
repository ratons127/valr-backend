from django.core.management.base import BaseCommand
from notifications.models import NotificationTemplate


class Command(BaseCommand):
    help = 'Create default notification templates'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force create templates even if they exist'
        )
    
    def handle(self, *args, **options):
        templates = [
            {
                'name': 'welcome_user',
                'title_template': 'Welcome to Rongever, {user_name}!',
                'message_template': 'Thank you for joining us. Your account has been successfully created. Start exploring our amazing features now!',
                'notification_type': 'success'
            },
            {
                'name': 'pdf_ready',
                'title_template': 'Your PDF is Ready!',
                'message_template': 'Hello {user_name}, your requested PDF document "{pdf_name}" has been generated and is ready for download.',
                'notification_type': 'pdf_ready'
            },
            {
                'name': 'payment_success',
                'title_template': 'Payment Successful',
                'message_template': 'Your payment of {amount} has been processed successfully. Transaction ID: {transaction_id}',
                'notification_type': 'success'
            },
            {
                'name': 'payment_failed',
                'title_template': 'Payment Failed',
                'message_template': 'Your payment could not be processed. Please check your payment method and try again. Error: {error_message}',
                'notification_type': 'error'
            },
            {
                'name': 'subscription_expiring',
                'title_template': 'Subscription Expiring Soon',
                'message_template': 'Hi {user_name}, your subscription will expire on {expiry_date}. Renew now to continue enjoying our services!',
                'notification_type': 'warning'
            },
            {
                'name': 'support_chat_reply',
                'title_template': 'New Support Message',
                'message_template': 'You have received a new message from our support team. Click to view and reply.',
                'notification_type': 'support_chat'
            },
            {
                'name': 'form_submission_success',
                'title_template': 'Form Submitted Successfully',
                'message_template': 'Your form "{form_name}" has been submitted successfully. We will process it and get back to you soon.',
                'notification_type': 'success'
            },
            {
                'name': 'account_verification',
                'title_template': 'Verify Your Account',
                'message_template': 'Please verify your email address by clicking the link sent to your email. This helps us keep your account secure.',
                'notification_type': 'info'
            },
            {
                'name': 'password_reset',
                'title_template': 'Password Reset Request',
                'message_template': 'You have requested to reset your password. Click the link in your email to create a new password. If you did not request this, please ignore.',
                'notification_type': 'warning'
            },
            {
                'name': 'maintenance_notice',
                'title_template': 'Scheduled Maintenance',
                'message_template': 'We will be performing scheduled maintenance on {maintenance_date} from {start_time} to {end_time}. Some services may be temporarily unavailable.',
                'notification_type': 'info'
            },
            {
                'name': 'feature_announcement',
                'title_template': 'New Feature Available!',
                'message_template': 'We have launched a new feature: {feature_name}. {feature_description} Try it now!',
                'notification_type': 'info'
            },
            {
                'name': 'security_alert',
                'title_template': 'Security Alert',
                'message_template': 'We detected a new login to your account from {device} at {login_time}. If this was not you, please secure your account immediately.',
                'notification_type': 'warning'
            }
        ]
        
        created_count = 0
        updated_count = 0
        skipped_count = 0
        
        for template_data in templates:
            template, created = NotificationTemplate.objects.get_or_create(
                name=template_data['name'],
                defaults=template_data
            )
            
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'✓ Created template: {template.name}')
                )
                created_count += 1
            elif options['force']:
                # Update existing template
                for key, value in template_data.items():
                    setattr(template, key, value)
                template.save()
                self.stdout.write(
                    self.style.WARNING(f'↻ Updated template: {template.name}')
                )
                updated_count += 1
            else:
                self.stdout.write(
                    self.style.WARNING(f'- Skipped existing template: {template.name}')
                )
                skipped_count += 1
        
        # Summary
        self.stdout.write('')
        self.stdout.write(f'Templates created: {created_count}')
        self.stdout.write(f'Templates updated: {updated_count}')
        self.stdout.write(f'Templates skipped: {skipped_count}')
        self.stdout.write(f'Total templates: {len(templates)}')
        
        if skipped_count > 0 and not options['force']:
            self.stdout.write('')
            self.stdout.write(
                self.style.WARNING(
                    'Use --force to update existing templates'
                )
            )