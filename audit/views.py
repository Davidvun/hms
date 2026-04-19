from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from core.decorators import admin_required, login_required_custom
from audit.models import ChangeRequest, ChangeRequestStatus, ChangeRequestType, AuditLog


@admin_required
def change_request_list(request):
    status_filter = request.GET.get('status', 'pending')
    requests = ChangeRequest.objects.filter(status=status_filter).select_related(
        'requested_by', 'reviewed_by', 'content_type'
    )
    return render(request, 'audit/change_request_list.html', {
        'requests': requests,
        'status_filter': status_filter,
        'pending_count': ChangeRequest.objects.filter(status=ChangeRequestStatus.PENDING).count()
    })


@admin_required
def change_request_review(request, pk):
    cr = get_object_or_404(ChangeRequest, pk=pk)
    if request.method == 'POST':
        action = request.POST.get('action')
        cr.reviewed_by = request.user
        cr.reviewed_at = timezone.now()
        cr.admin_notes = request.POST.get('admin_notes', '')

        if action == 'approve':
            cr.status = ChangeRequestStatus.APPROVED
            cr.save()

            # Apply the change
            try:
                model_class = cr.content_type.model_class()
                obj = model_class.objects.get(pk=cr.object_id)

                if cr.request_type == ChangeRequestType.DELETE:
                    obj.is_deleted = True
                    obj.save()
                    AuditLog.objects.create(
                        user=request.user, action='APPROVED_DELETE',
                        model_name=cr.content_type.model,
                        object_id=str(cr.object_id),
                        description=f"Soft-deleted {cr.content_type.model} #{cr.object_id}",
                        ip_address=request.META.get('REMOTE_ADDR')
                    )
                elif cr.request_type == ChangeRequestType.EDIT:
                    for field, value in cr.after_data.items():
                        if hasattr(obj, field):
                            setattr(obj, field, value)
                    obj.save()
                    AuditLog.objects.create(
                        user=request.user, action='APPROVED_EDIT',
                        model_name=cr.content_type.model,
                        object_id=str(cr.object_id),
                        description=f"Applied edit to {cr.content_type.model} #{cr.object_id}",
                        ip_address=request.META.get('REMOTE_ADDR')
                    )
                messages.success(request, "Change approved and applied.")
            except Exception as e:
                messages.error(request, f"Change approved but failed to apply: {e}")

        elif action == 'reject':
            cr.status = ChangeRequestStatus.REJECTED
            cr.save()
            AuditLog.objects.create(
                user=request.user, action='REJECTED_CHANGE',
                model_name=cr.content_type.model,
                object_id=str(cr.object_id),
                description=f"Rejected {cr.request_type} request #{pk}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, "Change request rejected.")

        return redirect('change_request_list')

    return render(request, 'audit/change_request_review.html', {'cr': cr})


@admin_required
def audit_log(request):
    logs = AuditLog.objects.all().select_related('user').order_by('-created_at')[:200]
    return render(request, 'audit/audit_log.html', {'logs': logs})
