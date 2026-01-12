from django.db import models
from django.conf import settings
from django.core.cache import cache
from rongever.storages import MediaStorage

class Document(models.Model):
    DOCUMENT_TYPE_CHOICES = [
        ('dd4', 'DD4 Document'),
        ('other', 'Other Document'),
        ('va', 'Va Document'),
        ('discharge_condition', 'Discharge Condition Document'),
        ('evidence', 'Evidence Document'),
    ]
    
    va_form = models.ForeignKey('VaForm', on_delete=models.CASCADE, related_name='documents')  # Link back to VaForm
    document_type = models.CharField(max_length=50, choices=DOCUMENT_TYPE_CHOICES)
    file = models.FileField(upload_to='documents/', storage=MediaStorage())
    normal_file = models.FileField(upload_to='normal_documents/', null=True, blank=True, storage=MediaStorage())
    
    def __str__(self):
        return f"{self.get_document_type_display()} - {self.va_form.user.email}"


class VaForm(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='vaform')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    extra_data = models.JSONField(default=dict, blank=True, null=True)
    submission_date = models.DateTimeField(auto_now_add=True)
    fax_job_id = models.CharField(max_length=100, blank=True, null=True)
    fax_status = models.CharField(max_length=20, choices=[('pending', 'Pending'), ('sent', 'Sent'), ("received", "Received"), ('failed', 'Failed')], default='pending')

    def __str__(self):
        return f"VaForm for {self.user.email} - {self.status}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.delete('form_review_data')
        cache.delete('admin_management_total_users_list')

class OtherDocument(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='other_documents'  # Unique related_name to avoid conflict with VaForm
    )
    document_name = models.CharField(max_length=300, blank=True, null=True)
    document_type = models.CharField(max_length=300, blank=True, null=True)
    file = models.FileField(upload_to='other_documents/', storage=MediaStorage())
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.document_name or 'Unnamed Document'} - {self.user.email}"
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.delete('document_list')



class Contact(models.Model):
    name = models.CharField(max_length=255)
    email = models.EmailField()
    subject = models.CharField(max_length=255)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_resolved = models.BooleanField(default=False)

    def __str__(self):
        return f"Contact from {self.name} - {self.subject}"


class UserSignature(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='signature')
    signature_image = models.TextField(null=True, blank=True)  
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Signature for {self.user.email}"
    


class EmailServiceConfig(models.Model):
    user_send_email = models.BooleanField(default=False)
    admin_send_email = models.BooleanField(default=False)
    admin_emails = models.TextField(blank=True, null=True, help_text="Comma-separated admin emails")

    def get_admin_emails(self):
        if self.admin_emails:
            return [email.strip() for email in self.admin_emails.split(',')]
        return []

    def __str__(self):
        return f"Email Service Config (User Send Email: {self.user_send_email}, Admin Send Email: {self.admin_send_email})"
    
    def save(self, *args, **kwargs):
        if not self.pk and EmailServiceConfig.objects.exists():
            raise ValueError('Only one EmailServiceConfig instance is allowed.')
        super().save(*args, **kwargs)
        cache.delete('email_service_config')


