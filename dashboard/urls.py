from django.urls import path
from . import views

urlpatterns = [
    # User-related paths
    path('users/list/', views.user_list, name='user_list'),
    # path()
    path('users/<int:user_id>/', views.user_detail, name='user_detail'),
    path('users/<int:user_id>/delete/', views.delete_user, name='delete_user'),

    # Form-related paths
    path('forms/review/', views.form_review, name='form_review'),
    path('forms/<int:form_id>/status/', views.status_update, name='status_update'),
    path('forms/<int:form_id>/delete/', views.delete_form, name='delete_form'),

    # Payment-related paths
    path('payments/list/', views.user_payment_list, name='user_payment_list'),
    path('payments/<int:payment_id>/delete/', views.delete_payment, name='delete_payment'),
    path('payments/<int:payment_id>/status/', views.update_payment_status, name='update_payment_status'),

    # Document-related paths
    path('documents/list/', views.document_list, name='document_list'),
    path('documents/<int:doc_id>/', views.document_detail, name='document_detail'),
    path('documents/<int:doc_id>/delete/', views.delete_document, name='delete_document'),
    path('submissions/', views.submission_managment_list, name='submission_management_list'),

    # Terms and Privacy Policy paths
    path('terms-and-conditions/', views.terms_and_conditions, name='terms_and_conditions'),
    path('privacy-policy/', views.privacy_policy, name='privacy_policy'),
    path('terms-and-conditions/update/', views.update_terms_and_conditions, name='update_terms_and_conditions'),
    path('privacy-policy/update/', views.update_privacy_policy, name='update_privacy_policy'),

    # Dashboard paths
    path('total-revenue/', views.total_revenue, name='total_revenue'),

    path('superadmin/dashboard_view/', views.dashboard_view, name='dashboard_view'),
    path('superadmin/create-admin/', views.create_admin_view, name='create_admin_view'),
    path('superadmin/total-submission/', views.total_submission_yearly, name='total_submission_yearly'),
    path('superadmin/management-users/', views.admin_management_view, name='admin_management_users'),
    path('superadmin/update/user-status/', views.update_user_status, name='update_user_status'),
    path('superadmin/role-change/', views.add_or_remove_admin, name='add_or_remove_admin'),
    path('superadmin/block-unblock-user/', views.block_or_unblock, name='block_or_unblock_user'),
    path('superadmin/management-plans/', views.admin_plan_view, name='admin_management_plans'),
    path('superadmin/activity-log/', views.activity_log, name='activity_log'),
]