
from rest_framework import status
from rest_framework.response import Response
from rest_framework.decorators import api_view, renderer_classes
from rest_framework.renderers import JSONRenderer
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import permission_classes

import stripe
from rest_framework.response import Response
from django.http import HttpResponse

from datetime import datetime

from dashboard.models import ActivityLog
from mainapp.serializers import OtherDocumentSerializer, VaFormSerializer
from .models import Subscription , SubscriptionPlan
from authentications.models import UserProfile, CustomUser
from .serializers import *
from mainapp.models import OtherDocument, VaForm
import os
from dotenv import load_dotenv
load_dotenv()
from django.views.decorators.csrf import csrf_exempt


stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
endpoint_secret =os.getenv("STRIPE_WEBHOOK_SECRET")


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_plan(request):
    if request.method == 'POST':
        serializer = CreateAndUpdatePlan(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def update_plan(request, plan_id):
    plan = get_object_or_404(SubscriptionPlan, id=plan_id)
    serializer = CreateAndUpdatePlan(data=request.data, instance=plan)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_checkout_session(request):
    DOMAIN = "https://www.valrpro.com/api/payment"

    plan_id = request.data.get("plan_id")
    
    try:
        plan = SubscriptionPlan.objects.get(id=plan_id)
        plan_name = plan.name
        duration_type = plan.duration_type
        
        price = float(plan.price)  # Ensure price is float
        
        # Validate price range (Stripe max amount is $999,999.99)
        if price <= 0 or price > 999999.99:
            return Response({"error": f"Invalid price: {price}. Price must be between $0.01 and $999,999.99"}, status=400)
            
    except SubscriptionPlan.DoesNotExist:
        return Response({"error": "Plan not found"}, status=404)
    except (ValueError, TypeError):
        return Response({"error": "Invalid price format"}, status=400)

    if not plan_id or not plan_name or not duration_type:
        return Response({"error": "Missing plan_id, plan_name, or duration_type"}, status=400)


    user = request.user

    try:
        # Calculate unit amount in cents and validate
        unit_amount = int(price * 100)
        
        # Stripe's maximum amount per item is $999,999.99 = 99999999 cents
        if unit_amount > 99999999:
            return Response({"error": f"Price too high: ${price}. Maximum allowed is $999,999.99"}, status=400)
        
        # Create the Stripe Checkout session
        session = stripe.checkout.Session.create(
            payment_method_types=["card"], 
            line_items=[{
                    'price_data': {
                        'currency': 'usd',
                        'unit_amount': unit_amount,
                        'product_data': {
                            'name': plan.name,
                        },
                        'recurring': {
                            'interval': 'month',
                            'interval_count': 1 if plan.duration_type == 'monthly' else (6 if plan.duration_type == 'half_yearly' else 12)
                        }
                    },
                    'quantity': 1,
                }],
            mode="subscription",
            success_url=f"https://www.valrpro.com/payment_success/",
            cancel_url=f"https://www.valrpro.com/payment_cancel",

            
            
            metadata={ 
                "user_id": str(user.id), 
                "plan_id": str(plan_id),
                "plan_type": duration_type, 
                "custom_note": "Tracking payment for subscription",
            },
        )

        return Response({
            "checkout_url": session.url,
            "session_id": session.id,
            "plan_name": plan_name,
            "price": price
        }, status=200)

    except stripe.error.InvalidRequestError as e:
        return Response({"error": f"Stripe validation error: {str(e)}"}, status=400)
    except Exception as e:
        return Response({"error": f"Checkout session creation failed: {str(e)}"}, status=500)


from rest_framework.decorators import api_view, renderer_classes
from rest_framework.renderers import JSONRenderer
from django.http import HttpResponse
import calendar




@csrf_exempt
@api_view(['POST'])
@renderer_classes([JSONRenderer])
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')


    try:
        # Verify the webhook signature
       event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
    except (ValueError, stripe.error.SignatureVerificationError) as e:
        return Response({"error": "Webhook signature failed"}, status=400)
    # ...existing code...

    if event["type"] == "checkout.session.completed":
        try:
            session = event["data"]["object"]
            metadata = session.get("metadata", {})
            user_id = metadata.get("user_id")
            plan_id = metadata.get("plan_id")
            stripe_subscription_id = session.get("subscription")

            if not user_id or not stripe_subscription_id:
                return Response({"error": "Missing user_id or subscription_id"}, status=400)

            user = get_object_or_404(CustomUser, id=user_id)
            subscription_plan = get_object_or_404(SubscriptionPlan, id=plan_id)

            # Fetch subscription details from Stripe
            try:
                stripe_subscription = stripe.Subscription.retrieve(stripe_subscription_id)
                subscription_item = stripe_subscription["items"]["data"][0]
                current_period_start = subscription_item.get("current_period_start")
                current_period_end = subscription_item.get("current_period_end")

                if not current_period_start or not current_period_end:
                    return Response({"error": "Missing subscription period information"}, status=400)
            except stripe.error.InvalidRequestError as e:
                return Response({"error": f"Invalid subscription ID: {str(e)}"}, status=400)
            except Exception as e:
                return Response({"error": f"Stripe error: {str(e)}"}, status=500)

            # Convert timestamps to datetime
            current_period_start = datetime.fromtimestamp(current_period_start)
            current_period_end = datetime.fromtimestamp(current_period_end)
                        
            # Try to get existing subscription or create new one
            try:
                subscription, created = Subscription.objects.get_or_create(
                    user=user,
                    defaults={
                        'plan': subscription_plan,
                        'start_date': current_period_start,
                        'end_date': current_period_end,
                        'is_active': True,
                        'price': subscription_plan.price,
                        'duration_type': subscription_plan.duration_type,
                        'duration_days': 30 if subscription_plan.duration_type == 'monthly' else (180 if subscription_plan.duration_type == 'half_yearly' else 365),
                        'status': "premium",
                        'stripe_subscription_id': stripe_subscription_id
                    }
                )
            except Exception as e:
                return Response({"error": f"Database error: {str(e)}"}, status=500)

            if not created:
                subscription.start_date = current_period_start
                subscription.end_date = current_period_end
                subscription.is_active = True
                subscription.plan = subscription_plan
                subscription.duration_days = 30 if subscription_plan.duration_type == 'monthly' else (180 if subscription_plan.duration_type == 'half_yearly' else 365)
                subscription.duration_type = subscription_plan.duration_type
                subscription.price = subscription_plan.price
                subscription.status = "premium"
                subscription.stripe_subscription_id = stripe_subscription_id
                subscription.save()

            log = ActivityLog.objects.create(
                user=user,
                action=f"Processed subscription for user {user.email} with plan {subscription_plan.name}",
                action_type='purchase'
            )
            log.save()
            return Response({"status": "success"}, status=200)

        except Exception as e:
            return Response({"error": str(e)}, status=400)


    elif event["type"] == "invoice.payment_failed" or event["type"] == "customer.subscription.deleted":
        try:
            session = event["data"]["object"]
            metadata = session.get("metadata", {})

            user_id = metadata.get("user_id")

            if user_id:
                try:
                    user = get_object_or_404(CustomUser, id=user_id)

                    # Deactivate the subscription if payment failed or subscription was deleted
                    subscription = Subscription.objects.get(user=user, is_active=True)
                    subscription.is_active = False
                    subscription.status = "cancelled"
                    subscription.save()
                    
                    # Log the deactivation
                    ActivityLog.objects.create(
                        user=user,
                        action=f"Subscription deactivated for user {user.email} due to {event['type']}",
                        action_type='cancellation'
                    )
                    
                except Subscription.DoesNotExist:
                    # Log that no subscription was found to deactivate
                    ActivityLog.objects.create(
                        user=user,
                        action=f"No active subscription found to deactivate for user {user.email}",
                        action_type='info'
                    )
                except Exception as e:
                    return Response({"error": f"Error deactivating subscription: {str(e)}"}, status=500)
        except Exception as e:
            return Response({"error": f"Webhook processing error: {str(e)}"}, status=500)
    
    return Response({"status": "success"}, status=200)


def checkout_success(request):
    return HttpResponse("Your checkout was successful!", status=200)


def checkout_cencel(request):
    return HttpResponse("Your checkout was successful!", status=200)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_subscription(request):
    user = request.user
    try:
        # Retrieve subscription for the current user
        subscription = Subscription.objects.get(user=user)
        serializer = SubscriptionSerializer(subscription)
        return Response({"subscription": serializer.data}, status=200)
    except Subscription.DoesNotExist:
        return Response({"message": "No subscription found for this user."}, status=404)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_all_subscription(request):
    all_subscriptions = Subscription.objects.all()

    all_data = []
    for sub in all_subscriptions:
        subscription = SubscriptionSerializer(sub)
        data = subscription.data
        document = []
        sub_user_id = sub.user.email
        sub_user = CustomUser.objects.filter(email=sub_user_id).first()
        user_profile = UserProfile.objects.filter(user=sub_user).first()
        if sub_user:
            user_details = {
                "id": sub_user.id,
                "email": sub_user.email,
                "name": user_profile.name,
                "phone": user_profile.phone_number,
                "address": user_profile.address,
                "image": user_profile.image.url if user_profile.image else None,
                "services_history": user_profile.services_history,
                "joined_date": user_profile.joined_date.strftime("%Y-%m-%d %H:%M:%S") if user_profile.joined_date else None
            }
        submission_objs = VaForm.objects.filter(user=sub_user)
        submission_serializer = VaFormSerializer(submission_objs, many=True)
        
        for submission_obj in submission_objs:
            document_obj = OtherDocument.objects.filter(user=sub_user)
            doc_serializer = OtherDocumentSerializer(document_obj, many=True)
            document_data = doc_serializer.data
            print(f"Document data: {document_data}")
            document.append({
                "va_form_id": submission_obj.id,
                "documents": document_data,
            })

        # submission_serializer_data = submission_serializer.data
        # for submission in submission_serializer_data:
        #     print(f"Submission data: {submission}")
        #     for doc in submission:
        #         print(f"Submission document: {doc}")
        #         doc['va_form'] = doc['file'].split('/')[-1] if 'file' in doc else None

        data["user_details"] = user_details
        data["submission_data"] = submission_serializer.data
        data["documents"] = document
        all_data.append(data)
    return Response(all_data, status=200)


@api_view(['GET'])
def get_all_plan(request):
    plans = SubscriptionPlan.objects.all()
    serializer = SubscriptionPlanSerializer(plans, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)



@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def create_and_update_plan(request):
    if request.method == 'POST':
        serializer = CreateAndUpdatePlan(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'PUT':
        plan_id = request.data.get('plan_id')
        if not plan_id:
            return Response({"error": "plan_id is required for update"}, status=status.HTTP_400_BAD_REQUEST)
        plan = get_object_or_404(SubscriptionPlan, id=plan_id)
        serializer = CreateAndUpdatePlan(plan, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



def get_invoices_by_subscription(subscription_id):
    try:
        invoices = stripe.Invoice.list(subscription=subscription_id)
        return invoices
    except stripe.error.StripeError as e:
        # Handle Stripe API errors
        print(f"Stripe Error: {e}")
        return None


def get_total_revenue_by_subscription(subscription_id):
    invoices = get_invoices_by_subscription(subscription_id)
    if not invoices:
        return 0  

    total_revenue = 0
    for invoice in invoices.auto_paging_iter():
        if invoice.get("paid", False):  
            total_revenue += invoice.get("price_paid", 0) / 100 

    return total_revenue


@api_view(["GET"])
def calculate_all_for_dashboard(request):
    subscriptions = Subscription.objects.all()
    if not subscriptions:
        return Response({"error": "Failed to fetch subscriptions from Stripe"}, status=500)

    user_count = Subscription.objects.all().count() 
    
    va_form_count = VaForm.objects.all().count()
    va_form_submission_app_count = VaForm.objects.filter(status="approved").count()  

    total_revenue = 0
    for subscription in subscriptions:
        if subscription.stripe_subscription_id is not None:
            subscription_revenue = get_total_revenue_by_subscription(subscription.stripe_subscription_id)
            total_revenue += subscription_revenue

    # Step 4: Build response
    response = {
        "total_user": user_count,
        "submission_count": va_form_count,
        "complete_rate": va_form_submission_app_count,
        "total_revenue": round(total_revenue, 2),   
    }
    return Response(response, status=200)




@api_view(["GET"])
def calculate_yearly_revenue(request):
    year_param = request.GET.get("year")
    try:
        year = int(year_param) if year_param else datetime.now().year
    except ValueError:
        year = datetime.now().year

    subscriptions = Subscription.objects.all()
    if not subscriptions:
        return Response({"error": "No subscriptions found"}, status=404)

    # Use month names
    month_names = [calendar.month_name[m] for m in range(1, 13)]
    monthly_revenue = {month: 0 for month in month_names}

    available_years = set()
    available_years.add(datetime.now().year)

    for subscription in subscriptions:
        if subscription.start_date and subscription.price:
            sub_year = subscription.start_date.year
            sub_month = subscription.start_date.month
            available_years.add(sub_year)
            if sub_year == year:
                month_name = calendar.month_name[sub_month]
                monthly_revenue[month_name] += float(subscription.price)

        if subscription.stripe_subscription_id:
            invoices = get_invoices_by_subscription(subscription.stripe_subscription_id)
            if invoices:
                for invoice in invoices.auto_paging_iter():
                    try:
                        created_ts = invoice.get("created")
                        if created_ts:
                            created_date = datetime.fromtimestamp(created_ts)
                            available_years.add(created_date.year)
                            if created_date.year == year:
                                month_name = calendar.month_name[created_date.month]
                                amount_paid = invoice.get("amount_paid") or invoice.get("amount_due") or 0
                                monthly_revenue[month_name] += (amount_paid / 100.0)
                    except Exception:
                        # Skip any malformed invoice entries but continue processing others
                        continue

    response = {
        "year": year,
        "available_years": sorted(list(available_years)),
        "monthly_revenue": monthly_revenue,
    }
    return Response(response, status=200)


@api_view(["GET"])
def calculate_yearly_submissions(request):
    year_param = request.GET.get("year")
    try:
        year = int(year_param) if year_param else datetime.now().year
    except ValueError:
        year = datetime.now().year

    form_submissions = VaForm.objects.all()
    month_names = [calendar.month_name[m] for m in range(1, 13)]
    monthly_submissions = {month: 0 for month in month_names}

    available_years = set()
    available_years.add(datetime.now().year)

    for submission in form_submissions:
        if submission.submission_date:
            submission_year = submission.submission_date.year
            submission_month = submission.submission_date.month
            available_years.add(submission_year)
            if submission_year == year:
                month_name = calendar.month_name[submission_month]
                monthly_submissions[month_name] += 1

    response = {
        "year": year,
        "available_years": sorted(list(available_years)),
        "monthly_submissions": monthly_submissions,
    }
    return Response(response, status=200)
