from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.contrib.auth import get_user_model
from .models import Notification, FCMDevice, NotificationTemplate
from .firebase_service import firebase_service

User = get_user_model()


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = [
        'title', 'user_email', 'notification_type', 'is_read', 
        'is_push_sent', 'created_at', 'action_buttons'
    ]
    list_filter = [
        'notification_type', 'is_read', 'is_push_sent', 'created_at',
        'user__role'
    ]
    search_fields = ['title', 'message', 'user__email', 'user__username']
    readonly_fields = [
        'id', 'fcm_message_id', 'is_push_sent', 'push_sent_at', 
        'created_at', 'updated_at'
    ]
    ordering = ['-created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Notification Info', {
            'fields': ('title', 'message', 'notification_type', 'user')
        }),
        ('Action & Data', {
            'fields': ('action_url', 'extra_data'),
            'classes': ('collapse',)
        }),
        ('Push Notification Status', {
            'fields': ('fcm_message_id', 'is_push_sent', 'push_sent_at'),
            'classes': ('collapse',)
        }),
        ('Read Status', {
            'fields': ('is_read', 'read_at')
        }),
        ('Timestamps', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def user_email(self, obj):
        return obj.user.email
    user_email.short_description = 'User Email'
    user_email.admin_order_field = 'user__email'
    
    def action_buttons(self, obj):
        if obj.is_read:
            mark_button = format_html(
                '<a class="button" href="{}">Mark Unread</a>',
                reverse('admin:notifications_notification_mark_unread', args=[obj.pk])
            )
        else:
            mark_button = format_html(
                '<a class="button" href="{}">Mark Read</a>',
                reverse('admin:notifications_notification_mark_read', args=[obj.pk])
            )
        
        resend_button = format_html(
            '<a class="button" href="{}">Resend Push</a>',
            reverse('admin:notifications_notification_resend_push', args=[obj.pk])
        )
        
        return format_html('{} {}', mark_button, resend_button)
    action_buttons.short_description = 'Actions'
    
    actions = ['mark_as_read', 'mark_as_unread', 'resend_push_notifications']
    
    def mark_as_read(self, request, queryset):
        count = 0
        for notification in queryset:
            if not notification.is_read:
                notification.mark_as_read()
                count += 1
        self.message_user(request, f'{count} notifications marked as read.')
    mark_as_read.short_description = 'Mark selected notifications as read'
    
    def mark_as_unread(self, request, queryset):
        count = queryset.update(is_read=False, read_at=None)
        self.message_user(request, f'{count} notifications marked as unread.')
    mark_as_unread.short_description = 'Mark selected notifications as unread'
    
    def resend_push_notifications(self, request, queryset):
        count = 0
        for notification in queryset:
            try:
                firebase_service.send_notification_to_user(
                    user=notification.user,
                    title=f"[RESENT] {notification.title}",
                    message=notification.message,
                    notification_type=notification.notification_type,
                    action_url=notification.action_url,
                    extra_data=notification.extra_data
                )
                count += 1
            except Exception as e:
                self.message_user(request, f'Failed to resend to {notification.user.email}: {e}', level='ERROR')
        
        self.message_user(request, f'{count} push notifications resent.')
    resend_push_notifications.short_description = 'Resend push notifications'


@admin.register(FCMDevice)
class FCMDeviceAdmin(admin.ModelAdmin):
    list_display = [
        'user_email', 'device_type', 'device_name', 'is_active', 
        'created_at', 'token_preview', 'action_buttons'
    ]
    list_filter = ['device_type', 'is_active', 'created_at']
    search_fields = ['user__email', 'user__username', 'device_name', 'device_token']
    readonly_fields = ['created_at', 'updated_at', 'token_preview']
    ordering = ['-created_at']
    
    fieldsets = (
        ('Device Info', {
            'fields': ('user', 'device_type', 'device_name', 'is_active')
        }),
        ('Token Info', {
            'fields': ('device_token', 'token_preview')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def user_email(self, obj):
        return obj.user.email
    user_email.short_description = 'User Email'
    user_email.admin_order_field = 'user__email'
    
    def token_preview(self, obj):
        if obj.device_token:
            return f"{obj.device_token[:20]}...{obj.device_token[-10:]}"
        return "No token"
    token_preview.short_description = 'Token Preview'
    
    def action_buttons(self, obj):
        validate_button = format_html(
            '<a class="button" href="{}">Validate Token</a>',
            reverse('admin:notifications_fcmdevice_validate', args=[obj.pk])
        )
        
        test_button = format_html(
            '<a class="button" href="{}">Send Test</a>',
            reverse('admin:notifications_fcmdevice_test', args=[obj.pk])
        )
        
        return format_html('{} {}', validate_button, test_button)
    action_buttons.short_description = 'Actions'
    
    actions = ['validate_tokens', 'send_test_notifications', 'deactivate_devices']
    
    def validate_tokens(self, request, queryset):
        valid_count = 0
        invalid_count = 0
        
        for device in queryset:
            if firebase_service.validate_token(device.device_token):
                if not device.is_active:
                    device.is_active = True
                    device.save()
                valid_count += 1
            else:
                device.is_active = False
                device.save()
                invalid_count += 1
        
        self.message_user(
            request, 
            f'Validation complete: {valid_count} valid, {invalid_count} invalid tokens.'
        )
    validate_tokens.short_description = 'Validate FCM tokens'
    
    def send_test_notifications(self, request, queryset):
        count = 0
        for device in queryset.filter(is_active=True):
            try:
                firebase_service.send_notification_to_user(
                    user=device.user,
                    title="Test Notification",
                    message=f"Test notification sent to your {device.device_type} device",
                    notification_type='info',
                    extra_data={'test': True}
                )
                count += 1
            except Exception as e:
                self.message_user(request, f'Failed to send test to {device.user.email}: {e}', level='ERROR')
        
        self.message_user(request, f'{count} test notifications sent.')
    send_test_notifications.short_description = 'Send test notifications'
    
    def deactivate_devices(self, request, queryset):
        count = queryset.update(is_active=False)
        self.message_user(request, f'{count} devices deactivated.')
    deactivate_devices.short_description = 'Deactivate selected devices'


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'notification_type', 'is_active', 'created_at', 'action_buttons'
    ]
    list_filter = ['notification_type', 'is_active', 'created_at']
    search_fields = ['name', 'title_template', 'message_template']
    ordering = ['name']
    
    fieldsets = (
        ('Template Info', {
            'fields': ('name', 'notification_type', 'is_active')
        }),
        ('Template Content', {
            'fields': ('title_template', 'message_template'),
            'description': 'Use {variable_name} for dynamic content'
        }),
        ('Metadata', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )
    
    readonly_fields = ['created_at']
    
    def action_buttons(self, obj):
        preview_button = format_html(
            '<a class="button" href="{}">Preview</a>',
            reverse('admin:notifications_notificationtemplate_preview', args=[obj.pk])
        )
        
        send_button = format_html(
            '<a class="button" href="{}">Send Test</a>',
            reverse('admin:notifications_notificationtemplate_send_test', args=[obj.pk])
        )
        
        return format_html('{} {}', preview_button, send_button)
    action_buttons.short_description = 'Actions'
    
    actions = ['duplicate_templates', 'send_test_from_templates']
    
    def duplicate_templates(self, request, queryset):
        count = 0
        for template in queryset:
            template.pk = None
            template.name = f"{template.name} (Copy)"
            template.is_active = False
            template.save()
            count += 1
        
        self.message_user(request, f'{count} templates duplicated.')
    duplicate_templates.short_description = 'Duplicate selected templates'
    
    def send_test_from_templates(self, request, queryset):
        # Send test notification to admin user using templates
        admin_user = request.user
        count = 0
        
        for template in queryset.filter(is_active=True):
            try:
                title, message = template.render({
                    'user_name': admin_user.get_full_name() or admin_user.username,
                    'admin_name': 'Admin',
                    'site_name': 'Rongever'
                })
                
                firebase_service.send_notification_to_user(
                    user=admin_user,
                    title=f"[TEST] {title}",
                    message=message,
                    notification_type=template.notification_type,
                    extra_data={'test': True, 'template': template.name}
                )
                count += 1
            except Exception as e:
                self.message_user(request, f'Failed to send from template {template.name}: {e}', level='ERROR')
        
        self.message_user(request, f'{count} test notifications sent from templates.')
    send_test_from_templates.short_description = 'Send test notifications using templates'


# Add custom admin site branding
admin.site.site_header = "Rongever Administration"
admin.site.site_title = "Rongever Admin"
admin.site.index_title = "Welcome to Rongever Admin Panel"