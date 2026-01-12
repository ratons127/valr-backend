import os
from django.shortcuts import render
from urllib3 import request
from authentications.models import CustomUser, UserProfile
from dashboard.serializers import ActivityLogSerializer, AdminCreateSerializer, CreateAndUpdatePlan, DocumentSerializer, SubmissionSerializer
from mainapp.models import Document, OtherDocument, VaForm
from mainapp.serializers import VaFormSerializer
from mainapp.utils import send_fax_multiple, send_va_form_status_email_to_user
from payment.models import Subscription, SubscriptionPlan
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from authentications.serializers import CustomUserSerializer
from .utils import is_admin, is_superuser
from .models import *
import datetime
import logging
import calendar
from django.db.models import Sum
from django.core.cache import cache
from rest_framework.pagination import PageNumberPagination


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_list(request):
    try:
        if not is_admin(request.user):
            return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)


        user_role = request.GET.get('role', 'user')
        # cache implementation
        if cache.get('admin_management_total_users_list'):
            users = cache.get('admin_management_total_users_list')
        else:
            users = CustomUser.objects.filter().order_by('id')
            cache.set('admin_management_total_users_list', users, timeout=60*15)  

        users = users.filter(role=user_role) if user_role else users

        user_data = []
        for user in users:
            submissions = VaForm.objects.filter(user=user).count()
            profile = UserProfile.objects.filter(user=user).first()  
            subscription = Subscription.objects.filter(user=user).first() 
            user_data.append({
                'id': user.id,
                'email': user.email,
                'role': user.role,
                'status': "Premium" if subscription else "Free Plan",
                'name': profile.name if profile else None,
                'joined_date': subscription.start_date if subscription else None,
                'end_date': subscription.end_date if subscription else None,
                'submissions_count': submissions,
            })
        logging.info(f"Fetched {len(user_data)} users with role '{user_role}'")
        return Response(user_data, status=status.HTTP_200_OK)
    except Exception as e:
        logging.error(f"Error in user_list: {str(e)}")
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    





@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_detail(request, user_id):
    if request.method == 'GET':
        try:
            if not is_admin(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

            user = CustomUser.objects.get(id=user_id)
            user_documents = Document.objects.filter(user=user)
            doc_serializer = DocumentSerializer(user_documents, many=True)
            submissions = VaForm.objects.filter(user=user)
            subm_serializer = SubmissionSerializer(submissions, many=True)
            profile = UserProfile.objects.filter(user=user).first()
            user_data = {
                'id': user.id,
                'image': profile.image.url if profile and profile.image else None,
                'email': user.email,
                'role': user.role,
                'status': "Active" if user.is_active else "Inactive",
                'name': profile.name if profile else None,
                'joined_date': profile.joined_date if profile else None,
                'services_history': profile.services_history if profile else None,
                'phone_number': profile.phone_number if profile else None,
                'address': profile.address if profile else None,
                'documents': doc_serializer.data,
                'submissions': subm_serializer.data,
            }
            
            return Response(user_data, status=status.HTTP_200_OK)
        except CustomUser.DoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
        

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_user(request, user_id):
    if request.method == 'DELETE':
        try:
            if not is_admin(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

            user = CustomUser.objects.get(id=user_id)
            user.delete()
            return Response({'message': 'User deleted successfully'}, status=status.HTTP_204_NO_CONTENT)
        except CustomUser.DoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def form_review(request):
    try:
        if not is_admin(request.user):
            return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
        
        if cache.get('form_review_data'):
            return Response(cache.get('form_review_data'), status=status.HTTP_200_OK)
        
        forms = VaForm.objects.all().order_by('-submission_date')
        form_data = VaFormSerializer(forms, many=True).data
        cache.set('form_review_data', form_data, timeout=3600)  
        return Response(form_data, status=status.HTTP_200_OK)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def status_update(request, form_id):
    if request.method == 'PUT':
        try:
            if not is_admin(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
            
            form = VaForm.objects.get(id=form_id)
            status_ = request.data.get('status')
            if status_ in ['approved', 'rejected', 'pending']:
                form.status = status_
                form.save()

                # utility function to send email notification to user
                send_va_form_status_email_to_user(form.user.email, status_, form)
                
                if status_ == 'approved':
                    # send fax using utility function
                    fax_status = send_fax_multiple(va_form_id=form.id)
                    
                    if fax_status["status"] == 200:
                        form.fax_status = 'sent'
                        form.fax_job_id = fax_status.get("job_id", None)
                        form.save() 
                        return Response({'message': 'Status updated successfully and fax sent.'}, status=status.HTTP_200_OK)
                    else:   
                        form.fax_status = 'failed'
                        form.save()     
                        return Response({'message': 'Status updated successfully but fax sending failed.', 'fax_error': fax_status["message"]}, status=status.HTTP_200_OK)
            
                return Response({'message': 'Status updated successfully'}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'Invalid status'}, status=status.HTTP_400_BAD_REQUEST)
        except VaForm.DoesNotExist:
            return Response({'error': 'Form not found'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_form(request, form_id):
    if request.method == 'DELETE':
        if not is_admin(request.user):
            return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            form = VaForm.objects.get(id=form_id)
            form.delete()
            return Response({'message': 'Form deleted successfully'}, status=status.HTTP_204_NO_CONTENT)
        except VaForm.DoesNotExist:
            return Response({'error': 'Form not found'}, status=status.HTTP_404_NOT_FOUND)
        


# =================== payment views ===================



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_payment_list(request):
    if request.method == 'GET':
        try:
            if not (is_admin(request.user) or is_superuser(request.user)):
                return Response({'error': 'You do not have permission to view this resource. Only admins and superusers can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
            
            payment_history = Subscription.objects.all()
            payment_data = []
            for payment in payment_history:
                user = payment.user
                payment_data.append({
                    'id': payment.id,
                    'user_email': user.email,
                    'user_name': user.user_profile.name if user.user_profile else None,
                    'plan': payment.plan.name if payment.plan else None,
                    'amount': payment.price if payment.price else None,
                    'start_date': payment.start_date if payment.start_date else None,
                    'end_date': payment.end_date if payment.end_date else None,
                    'auto_renew': payment.auto_renew if payment.auto_renew else None,
                    'duration_days': payment.duration_days if payment.duration_days else None,
                    'status': payment.status if payment.status else None,
                })
            return Response(payment_data, status=status.HTTP_200_OK)
        except CustomUser.DoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
        

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_payment(request, payment_id):
    if request.method == 'DELETE':
        try:
            if not is_admin(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
            
            payment = Subscription.objects.get(id=payment_id)
            payment.delete()
            return Response({'message': 'Payment record deleted successfully'}, status=status.HTTP_204_NO_CONTENT)
        except Subscription.DoesNotExist:
            return Response({'error': 'Payment record not found'}, status=status.HTTP_404_NOT_FOUND)
        

@api_view(['PUT'])
def update_payment_status(request, payment_id):
    if request.method == 'PUT':
        try:
            if not is_admin(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
            
            payment = Subscription.objects.get(id=payment_id)
            status_ = request.data.get('status')
            if status_ in ['active', 'inactive']:
                payment.is_active = True if status_ == 'active' else False
                payment.save()
                return Response({'message': 'Payment status updated successfully'}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'Invalid status'}, status=status.HTTP_400_BAD_REQUEST)
        except Subscription.DoesNotExist:
            return Response({'error': 'Payment record not found'}, status=status.HTTP_404_NOT_FOUND)
        



# ===================== document  =====================


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def document_list(request):
    if request.method == 'GET':
        if not is_admin(request.user):
            return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

        # cached_data = cache.get('document_list')
        # if cached_data:
        #     return Response(cached_data, status=status.HTTP_200_OK)

        
        all_data = []
        for user in CustomUser.objects.all():
            doc_data = []
            documents = OtherDocument.objects.filter(user=user)
            for doc in documents:
                doc_data.append({
                    'id': doc.id,
                    'user_email': doc.user.email,
                    'user_name': doc.user.user_profile.name if doc.user.user_profile else None,
                    'document_name': doc.document_name,
                    'document_type': doc.document_type,
                    'file_url': doc.file.url if doc.file else None,
                    'created_at': doc.created_at,
                    'updated_at': doc.updated_at,
                })
                
            if len(doc_data) != 0:
                all_data.append(doc_data)
        # cache.set('document_list', all_data, timeout=3600)
        return Response(all_data, status=status.HTTP_200_OK)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def document_detail(request, doc_id):
    if request.method == 'GET':
        try:
            if not is_admin(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
            
            document = OtherDocument.objects.get(id=doc_id)
            doc_data = {
                'id': document.id,
                'user_email': document.user.email,
                'user_name': document.user.user_profile.name if document.user.user_profile else None,
                'document_name': document.document_name,
                'document_type': document.document_type,
                'file_url': document.file.url if document.file else None,
                'created_at': document.created_at,
                'updated_at': document.updated_at,
            }
            return Response(doc_data, status=status.HTTP_200_OK)
        except OtherDocument.DoesNotExist:
            return Response({'error': 'Document not found'}, status=status.HTTP_404_NOT_FOUND)
        


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_document(request, doc_id):
    if request.method == 'DELETE':
        try:
            if not is_admin(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

            document = OtherDocument.objects.get(id=doc_id)
            document.delete()
            return Response({'message': 'Document deleted successfully'}, status=status.HTTP_204_NO_CONTENT)
        except OtherDocument.DoesNotExist:
            return Response({'error': 'Document not found'}, status=status.HTTP_404_NOT_FOUND)
        


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def submission_managment_list(request):
    if request.method == 'GET':
        if not is_admin(request.user):
            return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

        submissions = VaForm.objects.all()
        subm_data = []
        for subm in submissions:
            user = subm.user
            subm_data.append({
                'id': subm.id,
                'user_email': user.email,
                'user_name': user.user_profile.name if user.user_profile else None,
                'status': subm.status,
                'extra_data': subm.extra_data,
                'submission_date': subm.submission_date,
                'fax_status': subm.fax_status,
            })
        return Response(subm_data, status=status.HTTP_200_OK)
    




#  =============================== terms & conditions and privacy policy ===============================


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def terms_and_conditions(request):
    if request.method == 'GET':
        try:
            
            terms = TermsAndConditions.objects.first()
            if terms:
                return Response({'terms': terms.content}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'Terms and conditions not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def privacy_policy(request):
    if request.method == 'GET':
        try:
            privacy = PrivacyPolicy.objects.first()
            if privacy:
                return Response({'privacy': privacy.content}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'Privacy policy not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        

@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def update_terms_and_conditions(request):
    if request.method == 'PUT':
        try:
            if not (is_admin(request.user) or is_superuser(request.user)):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

            terms = TermsAndConditions.objects.first()
            terms_data = request.data.get('terms')
            if terms_data:
                if terms:
                    terms.content = terms_data
                    terms.save()
                    return Response({'message': 'Terms and conditions updated successfully'}, status=status.HTTP_200_OK)
                else:
                    terms = TermsAndConditions.objects.create(content=terms_data)
                    return Response({'message': 'Terms and conditions created successfully'}, status=status.HTTP_201_CREATED)
            else:
                return Response({'error': 'No terms data provided'}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        

@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def update_privacy_policy(request):
    if request.method == 'PUT':
        try:
            if not (is_admin(request.user) or is_superuser(request.user)):
                return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
            
            privacy = PrivacyPolicy.objects.first()
            privacy_data = request.data.get('privacy') 
            if not privacy:
                privacy = PrivacyPolicy.objects.create(content=privacy_data)
                return Response({'message': 'Privacy policy created successfully'}, status=status.HTTP_201_CREATED)
            privacy.content = privacy_data
            privacy.save()
            return Response({'message': 'Privacy policy updated successfully'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



# ===================== Superuser dashboard =====================

@api_view(['GET'])
def dashboard_view(request):
    user = request.user
    if not (is_superuser(user) or is_admin(user)):
        return Response({'error': 'You do not have permission to view this resource. Only superusers or admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

    total_users = CustomUser.objects.count()
    total_documents = OtherDocument.objects.count()
    total_submissions = VaForm.objects.count()
    total_payments = Subscription.objects.filter(is_active=True).aggregate(Sum('price'))['price__sum'] or 0

    context = {
        'total_users': total_users,
        'total_revenue': total_payments,
        'total_documents': total_documents,
        'total_submissions': total_submissions,
    }
    return Response(context, status=status.HTTP_200_OK)
  


@api_view(['GET'])
def total_revenue(request):
    if request.method == 'GET':
        if not (request.user.role == 'admin' or request.user.role == 'superuser'):
            return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

        year = request.GET.get('year')
        print(year)
        if year is None:
            year = datetime.datetime.now().year
        else:
            try:
                year = int(year)
            except ValueError:
                return Response({'error': 'Invalid year'}, status=status.HTTP_400_BAD_REQUEST)
        subscriptions = Subscription.objects.filter(
            status='premium',
            start_date__year=year
        )
        monthly_revenue = {}
        for month in range(1, 13):
            month_name = calendar.month_name[month]
            monthly_revenue[month_name] = 0

        for sub in subscriptions:
            month_name = calendar.month_name[sub.start_date.month]
            monthly_revenue[month_name] += float(sub.price)

        result = []
        for month in range(1, 13):
            month_name = calendar.month_name[month]
            result.append({
            'month': month_name,
            'revenue': monthly_revenue[month_name]
            })

        total = sum(monthly_revenue.values())

        return Response(result, status=status.HTTP_200_OK)



@api_view(['GET'])
def total_submission_yearly(request):
    if not (is_admin(request.user) or is_superuser(request.user)):
        return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

    total_submissions = VaForm.objects.count()
    
    year = request.GET.get('year')
    if year is None:
        year = datetime.datetime.now().year
    else:
        try:
            year = int(year)
        except ValueError:
            return Response({'error': 'Invalid year'}, status=status.HTTP_400_BAD_REQUEST)

    monthly_submissions = {}
    for month in range(1, 13):
        month_name = calendar.month_name[month]
        count = VaForm.objects.filter(submission_date__year=year, submission_date__month=month).count()
        monthly_submissions[month_name] = count

    result = []
    for month in range(1, 13):
        month_name = calendar.month_name[month]
        result.append({
            'month': month_name,
            'submissions': monthly_submissions[month_name]
        })

    total_submissions = sum(monthly_submissions.values())
    return Response(result, status=status.HTTP_200_OK)

 
@api_view(['GET'])
def activity_log(request):
    if not (is_admin(request.user) or is_superuser(request.user)):
        return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
    logs = ActivityLog.objects.all().order_by('-timestamp')
    serializer = ActivityLogSerializer(logs, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)





@api_view(['GET'])
def admin_management_view(request):
    user = request.user
    if not (is_admin(user) or is_superuser(user)):
        return Response({'error': 'You do not have permission to view this resource. Only admins can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)
    
    page = request.GET.get('page', 1)

    total_users_qs = CustomUser.objects.all().exclude(role='superuser').exclude(role='admin').order_by('id')
    paginator = PageNumberPagination()
    paginator.page_size = 15
    result_page = paginator.paginate_queryset(total_users_qs, request)
    serializer = CustomUserSerializer(result_page, many=True)
    return paginator.get_paginated_response(serializer.data)




@api_view(['PUT'])
def update_user_status(request):
    user_id = request.data.get('user_id')
    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    
    user_status = request.data.get('status')
    role = request.data.get('role')

    try: 
        if not (is_superuser(request.user)):
            return Response({'error': 'You do not have permission. Only superusers can change their own status.'}, status=status.HTTP_403_FORBIDDEN)

        if user_status is not None:
            user.is_active = user_status
        if role is not None:
            user.role = role

            log = ActivityLog.objects.create(
                user=request.user,
                action=f"Updated user {user.email} status to {user_status} and role to {role}",
                action_type='role_update'
            )
            log.save()
        user.save()
        return Response({'message': 'User status updated successfully.'}, status=status.HTTP_200_OK)
   
    except CustomUser.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




@api_view(['PUT'])
def add_or_remove_admin(request):
    user_id = request.data.get('user_id')
    
    if not (is_superuser(request.user)):
        return Response({'error': 'You do not have permission. Only superusers can change their own status.'}, status=status.HTTP_403_FORBIDDEN)
    try:
        user = CustomUser.objects.get(id=user_id)
        if user.role != 'admin':
            user.role = 'admin'
            user.is_staff = True
        else:
            user.role = 'user'
            user.is_staff = False
        user.save()
        if user.role != 'admin':
            return Response({'message': f'User {user.user_profile.name}  has been demoted to user.'}, status=status.HTTP_200_OK)
        else:
            return Response({'message': f'User {user.user_profile.name} has been promoted to admin.'}, status=status.HTTP_200_OK)
    except CustomUser.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)





@api_view(['PUT'])
def block_or_unblock(request):
    user_id = request.data.get('user_id')

    if not (is_superuser(request.user)):
        return Response({'error': 'You do not have permission. Only superusers can change their own status.'}, status=status.HTTP_403_FORBIDDEN)
    
    try:
        user = CustomUser.objects.get(id=user_id)
        user_block, created = UserBlock.objects.get_or_create(user=user)
        user_block.is_blocked = not user_block.is_blocked
        user_block.save()
        return Response({'message': 'Status updated successfully.', 'status': user_block.is_blocked}, status=status.HTTP_200_OK)
    except CustomUser.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)





@api_view(['GET', 'POST', 'PUT', 'DELETE'])
def admin_plan_view(request):
    if request.method == 'POST':
        try:
            if not is_superuser(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only superusers can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

            serializer = CreateAndUpdatePlan(data=request.data)
            if serializer.is_valid():
                plan = serializer.save()
                return Response({'message': 'Plan created successfully', 'plan_id': plan.id}, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    elif request.method == 'PUT':
        try:
            if not is_superuser(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only superusers can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

            plan_id = request.data.get('id')
            plan = SubscriptionPlan.objects.get(id=plan_id)
            serializer = CreateAndUpdatePlan(plan, data=request.data, partial=True)
            if serializer.is_valid():
                updated_plan = serializer.save()
                return Response({'message': 'Plan updated successfully', 'plan_id': updated_plan.id}, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except SubscriptionPlan.DoesNotExist:
            return Response({'error': 'Plan not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    elif request.method == 'GET':
        try:
            if not is_superuser(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only superusers can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

            plans = SubscriptionPlan.objects.all()
            serializer = CreateAndUpdatePlan(plans, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    elif request.method == 'DELETE':
        try:
            if not is_superuser(request.user):
                return Response({'error': 'You do not have permission to view this resource. Only superusers can access this endpoint.'}, status=status.HTTP_403_FORBIDDEN)

            plan_id = request.data.get('id')
            plan = SubscriptionPlan.objects.get(id=plan_id)
            plan.delete()
            return Response({'message': 'Plan deleted successfully'}, status=status.HTTP_204_NO_CONTENT)
        except SubscriptionPlan.DoesNotExist:
            return Response({'error': 'Plan not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




@api_view(['POST'])
def create_admin_view(request):
    if not is_superuser(request.user):
        return Response({'error': 'You do not have permission. Only superusers can create admin users.'}, status=status.HTTP_403_FORBIDDEN)
    serializer = AdminCreateSerializer(data=request.data)
    if serializer.is_valid():
        admin_user = serializer.save()
        return Response({'message': 'Admin user created successfully', 'admin_id': admin_user.id}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)