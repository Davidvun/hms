from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from core.models import Role
from core.decorators import role_required
from audit.models import AuditLog
from patients.models import Visit
from .models import Admission, AdmissionStatus


@role_required('doctor', 'admin')
def admission_create(request, visit_pk):
    visit = get_object_or_404(Visit, pk=visit_pk, is_deleted=False)
    if request.user.role == Role.DOCTOR and visit.doctor != request.user:
        messages.error(request, "Access denied.")
        return redirect('dashboard')
    if hasattr(visit, 'admission'):
        messages.warning(request, "Patient is already admitted.")
        return redirect('visit_detail', pk=visit_pk)
    if request.method == 'POST':
        d = request.POST
        admission = Admission.objects.create(
            visit=visit,
            ward=d['ward'],
            bed_number=d['bed_number'],
            daily_rate=d.get('daily_rate', 0),
            admission_notes=d.get('admission_notes', ''),
            admitted_by=request.user
        )
        AuditLog.objects.create(
            user=request.user, action='ADMIT_PATIENT', model_name='Admission',
            object_id=str(admission.id),
            description=f"Admitted {visit.patient} to Ward {admission.ward} Bed {admission.bed_number}",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, f"Patient admitted to Ward {admission.ward}, Bed {admission.bed_number}.")
        return redirect('visit_detail', pk=visit_pk)
    return render(request, 'admissions/admission_form.html', {'visit': visit})


@role_required('doctor', 'admin')
def patient_discharge(request, visit_pk):
    visit = get_object_or_404(Visit, pk=visit_pk, is_deleted=False)
    admission = get_object_or_404(Admission, visit=visit)
    if request.method == 'POST':
        admission.discharge_date = timezone.now()
        admission.status = AdmissionStatus.DISCHARGED
        admission.discharge_notes = request.POST.get('discharge_notes', '')
        admission.discharged_by = request.user
        admission.save()
        AuditLog.objects.create(
            user=request.user, action='DISCHARGE_PATIENT', model_name='Admission',
            object_id=str(admission.id), description=f"Discharged {visit.patient}",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, "Patient discharged.")
        return redirect('visit_detail', pk=visit_pk)
    return render(request, 'admissions/discharge_form.html', {'visit': visit, 'admission': admission})


@role_required('admin', 'nurse')
def admission_list(request):
    admissions = Admission.objects.filter(
        is_deleted=False, status=AdmissionStatus.ADMITTED
    ).select_related('visit__patient')
    return render(request, 'admissions/admission_list.html', {'admissions': admissions})
