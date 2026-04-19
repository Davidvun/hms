from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from core.models import Role
from core.decorators import role_required
from audit.models import AuditLog
from patients.models import Visit, VisitStatus
from .models import Triage, Consultation


@role_required('nurse', 'admin')
def triage_create(request, visit_pk):
    visit = get_object_or_404(Visit, pk=visit_pk, is_deleted=False)
    if hasattr(visit, 'triage'):
        messages.warning(request, "Triage already recorded for this visit.")
        return redirect('visit_detail', pk=visit_pk)
    if request.method == 'POST':
        d = request.POST
        try:
            triage = Triage.objects.create(
                visit=visit,
                temperature=d.get('temperature') or None,
                blood_pressure=d.get('blood_pressure', ''),
                pulse_rate=d.get('pulse_rate') or None,
                respiratory_rate=d.get('respiratory_rate') or None,
                weight=d.get('weight') or None,
                height=d.get('height') or None,
                oxygen_saturation=d.get('oxygen_saturation') or None,
                chief_complaint=d['chief_complaint'],
                notes=d.get('notes', ''),
                recorded_by=request.user
            )
            visit.status = VisitStatus.IN_PROGRESS
            visit.save()
            AuditLog.objects.create(
                user=request.user, action='CREATE_TRIAGE', model_name='Triage',
                object_id=str(triage.id), description=f"Triage recorded for visit {visit_pk}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, "Triage recorded.")
            return redirect('visit_detail', pk=visit_pk)
        except Exception as e:
            messages.error(request, f"Error: {e}")
    return render(request, 'clinical/triage_form.html', {'visit': visit})


@role_required('doctor', 'admin')
def consultation_create(request, visit_pk):
    visit = get_object_or_404(Visit, pk=visit_pk, is_deleted=False)
    # Doctor must be assigned to this visit
    if request.user.role == Role.DOCTOR and visit.doctor != request.user:
        messages.error(request, "You are not assigned to this patient.")
        return redirect('dashboard')
    if hasattr(visit, 'consultation'):
        return redirect('consultation_edit', visit_pk=visit_pk)
    if request.method == 'POST':
        d = request.POST
        consultation = Consultation.objects.create(
            visit=visit,
            presenting_complaint=d['presenting_complaint'],
            history=d.get('history', ''),
            examination_findings=d.get('examination_findings', ''),
            diagnosis=d['diagnosis'],
            treatment_plan=d['treatment_plan'],
            prescription=d.get('prescription', ''),
            follow_up_notes=d.get('follow_up_notes', ''),
            admit_patient='admit_patient' in d,
            discharge_patient='discharge_patient' in d,
            doctor=request.user
        )
        if consultation.discharge_patient:
            visit.status = VisitStatus.COMPLETED
            visit.save()
        AuditLog.objects.create(
            user=request.user, action='CREATE_CONSULTATION', model_name='Consultation',
            object_id=str(consultation.id), description=f"Consultation for visit {visit_pk}",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, "Consultation saved.")
        return redirect('visit_detail', pk=visit_pk)
    return render(request, 'clinical/consultation_form.html', {'visit': visit})


@role_required('doctor', 'admin')
def consultation_edit(request, visit_pk):
    visit = get_object_or_404(Visit, pk=visit_pk, is_deleted=False)
    if request.user.role == Role.DOCTOR and visit.doctor != request.user:
        messages.error(request, "Access denied.")
        return redirect('dashboard')
    consultation = get_object_or_404(Consultation, visit=visit)
    if request.method == 'POST':
        d = request.POST
        consultation.diagnosis = d.get('diagnosis', consultation.diagnosis)
        consultation.treatment_plan = d.get('treatment_plan', consultation.treatment_plan)
        consultation.prescription = d.get('prescription', consultation.prescription)
        consultation.follow_up_notes = d.get('follow_up_notes', consultation.follow_up_notes)
        consultation.save()
        messages.success(request, "Consultation updated.")
        return redirect('visit_detail', pk=visit_pk)
    return render(request, 'clinical/consultation_form.html', {'visit': visit, 'consultation': consultation})
