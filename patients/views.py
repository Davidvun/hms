from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Q
from core.models import User, Insurance, Role
from core.decorators import role_required, login_required_custom, admin_required
from audit.models import ChangeRequest, ChangeRequestType, AuditLog, ChangeRequestStatus
from .models import Patient, Visit, VisitStatus
import json
from django.contrib.contenttypes.models import ContentType


@login_required_custom
def patient_list(request):
    user = request.user
    q = request.GET.get('q', '')
    patients = Patient.objects.filter(is_deleted=False)

    # Accountants should not see patient list directly
    if user.role == Role.ACCOUNTANT:
        messages.error(request, "Access denied.")
        return redirect('dashboard')

    if q:
        patients = patients.filter(
            Q(full_name__icontains=q) | Q(patient_id__icontains=q) | Q(phone__icontains=q)
        )

    return render(request, 'patients/patient_list.html', {'patients': patients, 'q': q})


@role_required('receptionist', 'admin')
def patient_register(request):
    if request.method == 'POST':
        data = request.POST
        insurance_id = data.get('insurance')
        insurance = Insurance.objects.filter(pk=insurance_id, is_deleted=False).first() if insurance_id else None
        try:
            patient = Patient.objects.create(
                full_name=data['full_name'],
                age=data['age'],
                gender=data['gender'],
                phone=data['phone'],
                address=data['address'],
                insurance=insurance,
                registered_by=request.user
            )
            AuditLog.objects.create(
                user=request.user, action='REGISTER_PATIENT', model_name='Patient',
                object_id=str(patient.id), description=f"Registered patient {patient.full_name}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, f"Patient registered. ID: {patient.patient_id}")
            return redirect('patient_detail', pk=patient.pk)
        except Exception as e:
            messages.error(request, f"Error: {e}")

    insurances = Insurance.objects.filter(is_deleted=False, is_active=True)
    return render(request, 'patients/patient_form.html', {'insurances': insurances, 'action': 'Register'})


@login_required_custom
def patient_detail(request, pk):
    user = request.user
    patient = get_object_or_404(Patient, pk=pk, is_deleted=False)

    # Doctors can only see patients assigned to them
    if user.role == Role.DOCTOR:
        has_access = Visit.objects.filter(patient=patient, doctor=user, is_deleted=False).exists()
        if not has_access:
            messages.error(request, "You are not assigned to this patient.")
            return redirect('dashboard')

    # Accountants can see patient for billing, but only billing info
    visits = Visit.objects.filter(patient=patient, is_deleted=False).select_related('doctor')

    ctx = {'patient': patient, 'visits': visits}

    # Only show financial info to accountants and admins
    if user.role in [Role.ACCOUNTANT, Role.ADMIN]:
        from billing.models import Payment
        ctx['payments'] = patient.visits.filter(is_deleted=False).prefetch_related('payments')

    return render(request, 'patients/patient_detail.html', ctx)


@role_required('receptionist', 'admin')
def patient_edit_request(request, pk):
    patient = get_object_or_404(Patient, pk=pk, is_deleted=False)
    if request.method == 'POST':
        data = request.POST
        before = {
            'full_name': patient.full_name, 'age': patient.age,
            'gender': patient.gender, 'phone': patient.phone, 'address': patient.address
        }
        after = {
            'full_name': data.get('full_name', patient.full_name),
            'age': data.get('age', patient.age),
            'gender': data.get('gender', patient.gender),
            'phone': data.get('phone', patient.phone),
            'address': data.get('address', patient.address),
        }
        ct = ContentType.objects.get_for_model(Patient)
        ChangeRequest.objects.create(
            request_type=ChangeRequestType.EDIT,
            content_type=ct,
            object_id=pk,
            before_data=before,
            after_data=after,
            reason=data.get('reason', ''),
            requested_by=request.user
        )
        messages.success(request, "Edit request submitted. Awaiting admin approval.")
        return redirect('patient_detail', pk=pk)
    return render(request, 'patients/patient_edit_request.html', {'patient': patient})


@role_required('receptionist', 'admin')
def patient_delete_request(request, pk):
    patient = get_object_or_404(Patient, pk=pk, is_deleted=False)
    if request.method == 'POST':
        before = {'full_name': patient.full_name, 'patient_id': patient.patient_id}
        ct = ContentType.objects.get_for_model(Patient)
        ChangeRequest.objects.create(
            request_type=ChangeRequestType.DELETE,
            content_type=ct,
            object_id=pk,
            before_data=before,
            after_data={},
            reason=request.POST.get('reason', ''),
            requested_by=request.user
        )
        messages.success(request, "Delete request submitted. Awaiting admin approval.")
        return redirect('patient_list')
    return render(request, 'patients/confirm_delete_request.html', {'patient': patient})


# ─── VISITS ─────────────────────────────────────────────────────────────────

@role_required('receptionist', 'admin')
def visit_create(request, patient_pk):
    patient = get_object_or_404(Patient, pk=patient_pk, is_deleted=False)
    doctors = User.objects.filter(role=Role.DOCTOR, is_active=True, is_deleted=False)
    if request.method == 'POST':
        doctor_id = request.POST.get('doctor')
        doctor = get_object_or_404(User, pk=doctor_id, role=Role.DOCTOR)
        visit = Visit.objects.create(
            patient=patient,
            doctor=doctor,
            assigned_by=request.user,
            notes=request.POST.get('notes', '')
        )
        AuditLog.objects.create(
            user=request.user, action='CREATE_VISIT', model_name='Visit',
            object_id=str(visit.id), description=f"Created visit for {patient} → Dr. {doctor}",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, f"Visit created and assigned to Dr. {doctor.get_full_name()}.")
        return redirect('patient_detail', pk=patient.pk)
    return render(request, 'patients/visit_form.html', {'patient': patient, 'doctors': doctors})


@login_required_custom
def visit_detail(request, pk):
    user = request.user
    visit = get_object_or_404(Visit, pk=pk, is_deleted=False)

    # Enforce doctor can only see their own visits
    if user.role == Role.DOCTOR and visit.doctor != user:
        messages.error(request, "Access denied.")
        return redirect('dashboard')

    ctx = {'visit': visit}
    if user.role in [Role.DOCTOR, Role.ADMIN]:
        from clinical.models import Triage, Consultation
        ctx['triage'] = getattr(visit, 'triage', None)
        ctx['consultation'] = getattr(visit, 'consultation', None)
        from laboratory.models import LabRequest
        ctx['lab_requests'] = visit.lab_requests.filter(is_deleted=False)

    return render(request, 'patients/visit_detail.html', ctx)
