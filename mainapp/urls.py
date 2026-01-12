from django.urls import path, include
from . import views

urlpatterns = [
    path('vaform/submit/', views.submit_form_api, name='submit_va_form'),
    path('vaform/evidences/', views.evidence_view, name='evidence_view'),

    path('all-vaform/user/', views.va_form_list, name='get_user_va_forms'),
    path('vaform/update-status/<int:form_id>/', views.update_va_form_status, name='update_va_form_status'),
    path('vaform/delete/<int:form_id>/', views.delete_va_form, name='delete_va_form'),
    path('narration/narration_genarate/', views.genarate_narration, name='genarate_narration'),
    path('send-fax/', views.send_fax, name='send-fax'),

    path('vaform/generated/list/', views.generated_va_form_list, name='generated_va_form_list'),
    path('vaform/va_form_pdf_list/<int:form_id>/', views.va_form_pdf_list, name='va_form_pdf_list'),
    path('email/get_in_touch_today/', views.get_in_touch_today, name='get_in_touch_today'),

    path('fax-webhook/', views.fax_webhook, name='fax_webhook'),
]
