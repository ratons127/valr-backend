
from dashboard.models import UserBlock
from rest_framework import serializers

from dashboard.utils import user_is_blocked
from .models import CustomUser, OTP, UserProfile 
from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate

from payment.models import Subscription
User = get_user_model()

def generate_otp():
    return str(random.randint(100000, 999999))  


from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
import random

def send_otp_email(email, otp):
    user = CustomUser.objects.filter(email=email).first()
    name = user.first_name if user.first_name else user.username
    html_content = render_to_string('otp_email_template.html', {'otp': otp, 'email': email, 'name': name})
    msg = EmailMultiAlternatives(
        subject='Your OTP Code',
        body=f'Your OTP is {otp}',
        from_email='info@valrpro.com',
        to=[email]
    )
    msg.attach_alternative(html_content, "text/html")
    msg.send(fail_silently=False)


class CustomUserSerializer(serializers.ModelSerializer):
    user_profile = serializers.SerializerMethodField()
    is_blocked = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'is_active', 'is_staff', 'is_superuser', 'role', 'user_profile', 'is_blocked']
        read_only_fields = ['id', 'is_active', 'is_staff', 'is_superuser']

    def get_user_profile(self, obj):
        try:
            profile = obj.user_profile
            return UserGetProfileSerializer(profile).data
        except UserProfile.DoesNotExist:
            return None

    def get_is_blocked(self, obj):
        return (user_is_blocked(obj)["status"] == True)

class CustomUserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    name = serializers.CharField(write_only=True)  # Add name as a write-only field for UserProfile

    class Meta:
        model = User
        fields = ['id', 'email', 'password', 'role', 'name']  # Include name in fields
    
    def create(self, validated_data):
        # Extract name from validated_data
        name = validated_data.pop('name') 
        user = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            role=validated_data.get('role', 'user')
        )
        UserProfile.objects.create(
            user=user,
            name=name  # Pass name to UserProfile
        )
        
        Subscription.objects.create(user=user)
        return user

class OTPSerializer(serializers.ModelSerializer):
    class Meta:
        model = OTP
        fields = ['id', 'email', 'otp', 'created_at', 'attempts']
        read_only_fields = ['id', 'created_at', 'attempts']

class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ['id', 'user', 'name', 'image', 'phone_number', 'address', 'joined_date']
        read_only_fields = ['id', 'joined_date']


class UserGetProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ['id', 'name', 'image', 'phone_number', 'address', 'joined_date']
        read_only_fields = ['id', 'joined_date']


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
   

    def validate(self, data):
        email = data.get('email')
        password = data.get('password')
        
        user = authenticate(email=email, password=password)
        if not user:
            raise serializers.ValidationError("Invalid credentials ")
        return user