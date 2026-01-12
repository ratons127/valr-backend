from dashboard.models import UserBlock

def is_admin(user):
    return user.role == 'admin' or user.role == 'superuser'

def is_superuser(user):
    return user.role == 'superuser'

def user_is_blocked(user):
    if UserBlock.objects.filter(user=user, is_blocked=True).exists():
        return { "status": True, "error": "Your account has been blocked. Please contact Bijoy Vai."}
    return { "status": False }
