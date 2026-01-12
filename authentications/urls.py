from django.urls import path
from . import views

urlpatterns = [
    path('register/', views.register_user),
    path('register/verify/', views.register_otp_verification),
    path('login/', views.login),
    path('admin/login/', views.admin_login),
    path('users/', views.list_users),
    path('profile/', views.user_profile),
    path('otp/create/', views.create_otp),
    path('otp/verify/', views.verify_otp),
    path('password-reset/request/', views.request_password_reset),
    path('password-reset/confirm/', views.reset_password),
    path('password-change/', views.change_password),
    path('refresh-token/', views.refresh_token),
]
