from .models import expiring_soon_for, is_owner


def alerts(request):
    user = request.user
    if not user.is_authenticated:
        return {}
    return {'expiring_leases': expiring_soon_for(user), 'is_owner': is_owner(user)}
