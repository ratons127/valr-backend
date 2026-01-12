from celery import shared_task
from datetime import datetime
from dashboard import models
from payment.models import Subscription
import time

@shared_task
async def send_revenue_report():
    time.sleep(10)  # Simulate a delay for the task
    last_month_revenue = Subscription.objects.filter(
        start_date__month=datetime.now().month()
    ).values('price').aggregate(total_revenue=models.Sum('price'))

    print(f"Total Revenue for the month: {last_month_revenue['total_revenue']}")


send_revenue_report()