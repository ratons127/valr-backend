from django.db import models

from authentications.models import CustomUser

# Create your models here.
class TermsAndConditions(models.Model):
    content = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.content
 
class PrivacyPolicy(models.Model):
    content = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.content


class ActivityLog(models.Model):

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    action = models.CharField(max_length=255)
    action_type = models.CharField(max_length=50, choices=[
        ('registration', 'Registration'),
        ('role_update', 'Admin'),
        ('purchase', 'Purchase'),
        ('form_submission', 'Form Submission')
    ])
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} - {self.action} - {self.timestamp}"
    




class UserBlock(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    is_blocked = models.BooleanField(default=False)
    blocked_at = models.DateTimeField(auto_now_add=True)
    unblock_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        status = "Blocked" if self.is_blocked else "Active"
        return f"{self.user.email} - {status}"