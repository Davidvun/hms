from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from core.models import Role
from core.decorators import role_required
from audit.models import AuditLog
from patients.models import Visit
from .models import LabRequest, LabResult, LabRequestStatus


@role_required('doctor', 'admin')
def lab_request_create(request, visit_pk):
    visit = get_object_or_404(Visit, pk=visit_pk, is_deleted=False)
    if request.user.role == Role.DOCTOR and visit.doctor != request.user:
        messages.error(request, "Access denied.")
        return redirect('dashboard')
    if request.method == 'POST':
        d = request.POST
        lab = LabRequest.objects.create(
            visit=visit,
            test_name=d['test_name'],
            test_description=d.get('test_description', ''),
            urgency=d.get('urgency', 'routine'),
            requested_by=request.user
        )
        AuditLog.objects.create(
            user=request.user, action='REQUEST_LAB', model_name='LabRequest',
            object_id=str(lab.id), description=f"Lab request {lab.test_name} for visit {visit_pk}",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, f"Lab test '{lab.test_name}' requested.")
        return redirect('visit_detail', pk=visit_pk)
    return render(request, 'laboratory/lab_request_form.html', {'visit': visit})


@role_required('lab_technician', 'admin')
def lab_queue(request):
    labs = LabRequest.objects.filter(
        is_deleted=False,
        status__in=[LabRequestStatus.PAID, LabRequestStatus.REQUESTED, LabRequestStatus.IN_PROGRESS]
    ).select_related('visit__patient').order_by('urgency', 'created_at')
    return render(request, 'laboratory/lab_queue.html', {'labs': labs})


@role_required('lab_technician', 'admin')
def lab_result_upload(request, lab_pk):
    lab = get_object_or_404(LabRequest, pk=lab_pk, is_deleted=False)
    if request.method == 'POST':
        d = request.POST
        result = LabResult.objects.create(
            lab_request=lab,
            result_text=d['result_text'],
            reference_range=d.get('reference_range', ''),
            interpretation=d.get('interpretation', ''),
            performed_by=request.user,
            result_file=request.FILES.get('result_file')
        )
        lab.status = LabRequestStatus.COMPLETED
        lab.save()
        AuditLog.objects.create(
            user=request.user, action='UPLOAD_LAB_RESULT', model_name='LabResult',
            object_id=str(result.id), description=f"Result uploaded for lab {lab_pk}",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, "Lab result uploaded.")
        return redirect('lab_queue')
    return render(request, 'laboratory/lab_result_form.html', {'lab': lab})
