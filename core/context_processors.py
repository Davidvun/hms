from audit.models import ChangeRequest, ChangeRequestStatus

def pending_changes(request):
    if request.user.is_authenticated and request.user.role == 'admin':
        count = ChangeRequest.objects.filter(status=ChangeRequestStatus.PENDING).count()
        return {'pending_change_count': count}
    return {'pending_change_count': 0}
