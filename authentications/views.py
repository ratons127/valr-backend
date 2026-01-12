
from django.contrib.auth.hashers import make_password
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import get_user_model
from dashboard.models import ActivityLog
from dashboard.utils import user_is_blocked
from .models import OTP, CustomUser, UserProfile
from .serializers import (
    CustomUserSerializer,
    CustomUserCreateSerializer,
    UserProfileSerializer,
    OTPSerializer,
    LoginSerializer
)

from rest_framework_simplejwt.tokens import RefreshToken
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
import random
from django.core.cache import cache


def generate_otp():
    return str(random.randint(100000, 999999))  

User = get_user_model()


def send_otp_email(email, otp):
    user = CustomUser.objects.filter(email=email).first()
    name = user.first_name if user.first_name else ""
    html_content = render_to_string('otp_email_template.html', {'otp': otp, 'email': email, 'name': name})
    msg = EmailMultiAlternatives(
        subject='Your OTP Code',
        body=f'Your OTP is {otp}',
        from_email='info@valrpro.com',
        to=[email]
    )
    msg.attach_alternative(html_content, "text/html")
    msg.send(fail_silently=False)



@api_view(['POST'])
@permission_classes([AllowAny])
def register_user(request):
    serializer = CustomUserCreateSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        user.is_active = False
        user.save()
        otp = generate_otp()
        send_otp_email(email=user.email, otp=otp)

        if OTP.objects.filter(email=user.email).exists():
            OTP.objects.filter(email=user.email).delete()
        otp_obj = OTP.objects.create(email=user.email, otp=otp)

        log = ActivityLog.objects.create(
                user=user,
                action=f"Registered new user {user.email}",
                action_type='user_registration'
            )
        log.save()
        
        return Response({"message": "User registered successfully. Please verify OTP sent to your email."}, status=status.HTTP_201_CREATED)
    else:
        email = request.data.get('email')
        user = CustomUser.objects.get(email=email)
        if user.is_active == False:
            otp = generate_otp()
            send_otp_email(email=user.email, otp=otp)

            if OTP.objects.filter(email=user.email).exists():
                OTP.objects.filter(email=user.email).delete()
            otp_obj = OTP.objects.create(email=user.email, otp=otp)
            return Response({"message": "User already registered and User email not verified. Please verify OTP sent to your email."}, status=status.HTTP_200_OK)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)




@api_view(["POST"])
@permission_classes([AllowAny])
def register_otp_verification(request):
    email = request.data.get('email')
    otp_value = request.data.get('otp')

    try:
        otp_obj = OTP.objects.get(email=email)
        if otp_obj.otp == otp_value:
            if not otp_obj.is_expired():
                user = User.objects.get(email=email)
                user.is_active = True
                user.save()
                otp_obj.delete()

                log = ActivityLog.objects.create(
                    user=user,
                    action=f"Verified OTP for user {user.email}",
                    action_type='otp_verification'
                )
                log.save()

                return Response({"message": "OTP verified successfully, account activated."})
            return Response({"error": "OTP expired"}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"error": "Incorrect OTP"}, status=status.HTTP_400_BAD_REQUEST)
    except OTP.DoesNotExist:
        return Response({"error": "No OTP found for this email"}, status=status.HTTP_404_NOT_FOUND)
    except User.DoesNotExist:
        return Response({"error": "User with this email does not exist"}, status=status.HTTP_404_NOT_FOUND)





@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    try:
        serializer = LoginSerializer(data=request.data)

        email = request.data.get('email')
        if email:
            try:
                user_instance = CustomUser.objects.get(email=email)
            except CustomUser.DoesNotExist:
                return Response({"error": "Invalid credentials", "resend_otp": False}, status=status.HTTP_400_BAD_REQUEST)
            if not user_instance.is_active:
                otp = generate_otp()
                send_otp_email(email = email, otp=otp)
                if OTP.objects.filter(email=email).exists():
                    OTP.objects.filter(email=email).delete()
                otp_obj = OTP.objects.create(email=email, otp=otp)
                return Response({"error": "Your account is inactive. Please verify your email.", "resend_otp": True}, status=status.HTTP_426_UPGRADE_REQUIRED)

        if serializer.is_valid():
            user = serializer.validated_data
            refresh = RefreshToken.for_user(user)

            # Choose profile based on role
            profile_serializer = None
            if user.role in ['user', 'admin', 'superuser']:
                try:
                    profile = user.user_profile
                except UserProfile.DoesNotExist:
                    profile = UserProfile.objects.create(user=user, name=user.email.split('@')[0])
                profile_serializer = UserProfileSerializer(profile)
            
            if user_is_blocked(user)["status"] == True:
                return Response({"error": "User is blocked.", "resend_otp": False}, status=status.HTTP_403_FORBIDDEN)
            
            if not user.role == 'user':
                return Response({"error": "You do not have permission to access this resource.", "resend_otp": False}, status=status.HTTP_403_FORBIDDEN)
            
            return Response({
                "message": "User login successful",
                "access_token": str(refresh.access_token),
                "refresh_token": str(refresh),
                "profile": profile_serializer.data if profile_serializer else None,
                "email": user.email,
                "role": user.role,
            }, status=status.HTTP_200_OK)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)




@api_view(["POST"])
@permission_classes([AllowAny])
def admin_login(request):
    # try:
        serializer = LoginSerializer(data=request.data)
        email = request.data.get('email')
        if email:
            try:
                user_instance = CustomUser.objects.get(email=email)
            except CustomUser.DoesNotExist:
                return Response({"error": "Invalid credentials", "resend_otp": False}, status=status.HTTP_400_BAD_REQUEST)
            if not user_instance.is_active:
                otp = generate_otp()
                send_otp_email(email = email, otp=otp)
                if OTP.objects.filter(email=email).exists():
                    OTP.objects.filter(email=email).delete()
                otp_obj = OTP.objects.create(email=email, otp=otp)
                return Response({"error": "Your account is inactive.Please Verify your email.", "resend_otp": True}, status=status.HTTP_426_UPGRADE_REQUIRED)

        
        if serializer.is_valid():
            user = serializer.validated_data
            refresh = RefreshToken.for_user(user)

            # Choose profile based on role
            profile_serializer = None
            if user.role in ['user', 'admin', 'superuser']:
                try:
                    profile = user.user_profile
                except UserProfile.DoesNotExist:
                    profile = UserProfile.objects.create(user=user, name=user.email.split('@')[0])
                profile_serializer = UserProfileSerializer(profile)
            
            if user_is_blocked(user)["status"] == True:
                return Response({"error": "User is blocked"}, status=status.HTTP_403_FORBIDDEN)

            if not (user.role == 'admin' or user.role == 'superuser'):
                return Response({"error": "You do not have permission to access this resource."}, status=status.HTTP_403_FORBIDDEN)

            return Response({
                "message": "Admin login successful",
                "access_token": str(refresh.access_token),
                "refresh_token": str(refresh),
                "profile": profile_serializer.data if profile_serializer else None,
                "email": user.email,
                "role": user.role,
            }, status=status.HTTP_200_OK)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # except Exception as e:
    #     return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_users(request):
    users = User.objects.all()
    serializer = CustomUserSerializer(users, many=True)
    return Response(serializer.data)


from django.utils import timezone
from datetime import timedelta

now = timezone.now()
end_range = now + timedelta(days=7)




@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def user_profile(request):
    try:
        profile = cache.get(f'user_profile_{request.user.id}')
        if not profile:
            profile = request.user.user_profile
            cache.set(f'user_profile_{request.user.id}', profile, timeout=300)
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    if request.method == 'GET':
        serializer = UserProfileSerializer(profile)
        data = serializer.data  
        data['email'] = request.user.email  
 
        user_subscription = request.user.subscriptions.filter(is_active=True).last()

        if user_subscription and user_subscription.end_date and user_subscription.end_date >= timezone.now():
            data['is_subscribed'] = True
            data['subscription_end_date'] = user_subscription.end_date
            data['subscription_plan'] = (
                user_subscription.plan.name if user_subscription and user_subscription.plan else "Free"
            )
        else:
            data['is_subscribed'] = False
            data['subscription_end_date'] = None
            data['subscription_plan'] = "Free"
        data['role'] = request.user.role
        data['is_submited_va_form'] = request.user.vaform.exists()
        return Response(data)

    if request.method == 'PUT':
        serializer = UserProfileSerializer(profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            data = serializer.data
            data['email'] = request.user.email
            return Response(data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)





@api_view(['POST'])
@permission_classes([AllowAny])
def create_otp(request):
    email = request.data.get('email')
    if not email:
        return Response({'error': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)
    otp = generate_otp()
    otp_data = {'email': email, 'otp': otp}

    OTP.objects.filter(email=email).delete()
    serializer = OTPSerializer(data=otp_data)

    if serializer.is_valid():
        serializer.save()
        send_otp_email(email=email, otp=otp)
        return Response({"message": "OTP created and sent to email"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def verify_otp(request):
    email = request.data.get('email')
    otp_value = request.data.get('otp')
    type_ = request.data.get('type', 'forgot_password') 
    
    try:
        otp_obj = OTP.objects.get(email=email)
        if otp_obj.otp == otp_value:
            if not otp_obj.is_expired():
                if type_ == 'registration':
                    try:
                        user = User.objects.get(email=email)
                    except User.DoesNotExist:
                        return Response({"error": "User with this email does not exist"}, status=status.HTTP_404_NOT_FOUND)
                    user.is_active = True
                    user.save()

                    log = ActivityLog.objects.create(
                        user=user,
                        action=f"Verified OTP for user {user.email}",
                        action_type='otp_verification'
                    )
                    log.save()
                    
                return Response({"message": "OTP verified successfully"})
            return Response({"error": "OTP expired"}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"error": "Incorrect OTP"}, status=status.HTTP_400_BAD_REQUEST)
    except OTP.DoesNotExist:
        return Response({"error": "No OTP found for this email"}, status=status.HTTP_404_NOT_FOUND)



@api_view(['POST'])
@permission_classes([AllowAny])
def request_password_reset(request):
    email = request.data.get('email')
    if not email:
        return Response({'error': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)

    otp = generate_otp()
    otp_data = {'email': email, 'otp': otp}

    OTP.objects.filter(email=email).delete()
    serializer = OTPSerializer(data=otp_data)

    if serializer.is_valid():
        serializer.save()
        user = User.objects.filter(email=email).first()
        if not user:
            return Response({'error': 'User with this email does not exist'}, status=status.HTTP_404_NOT_FOUND)
        send_otp_email(email=email, otp=otp)
        return Response({"message": "Password reset requested successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



@api_view(['POST'])
@permission_classes([AllowAny])
def reset_password(request):
    email = request.data.get('email')
    otp_value = request.data.get('otp')
    new_password = request.data.get('new_password')

    if not all([email, otp_value, new_password]):
        return Response({'error': 'All fields are required'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        otp_obj = OTP.objects.get(email=email)
        if otp_obj.otp != otp_value:
            return Response({'error': 'Invalid OTP'}, status=status.HTTP_400_BAD_REQUEST)

        # Update password
        user = User.objects.get(email=email)
        user.password = make_password(new_password)
        user.save()

        # Clean up OTP
        otp_obj.delete()

        return Response({'message': 'Password reset successful'})
    except OTP.DoesNotExist:
        return Response({'error': 'No OTP found for this email'}, status=status.HTTP_404_NOT_FOUND)
    except User.DoesNotExist:
        return Response({'error': 'User with this email does not exist'}, status=status.HTTP_404_NOT_FOUND)
    


from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


    
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password(request):
    current_password = request.data.get('current_password')
    new_password = request.data.get('new_password')

    if not current_password or not new_password:
        return Response({'error': 'Current password and new password are required.'}, status=status.HTTP_400_BAD_REQUEST)

    user = request.user

    if not user.check_password(current_password):
        return Response({'error': 'Current password is incorrect.'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        validate_password(new_password, user)
    except ValidationError as e:
        return Response({'error': e.messages}, status=status.HTTP_400_BAD_REQUEST)

    user.set_password(new_password)
    user.save()

    return Response({'message': 'Password changed successfully.'}, status=status.HTTP_200_OK)



@api_view(['POST'])
@permission_classes([])
def refresh_token(request):
    if request.method == 'POST':
        refresh_token = request.data.get("refresh_token")
        if not refresh_token:
            return Response({"error": "Refresh token is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh_token)
            access_token = str(token.access_token)
            return Response({"access_token": access_token}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": "Invalid refresh token"}, status=status.HTTP_400_BAD_REQUEST)