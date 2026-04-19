from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate, update_session_auth_hash
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm
from django.contrib import messages
from django.db.models import Count, Q
from .models import User, Insurance, Role
from .decorators import admin_required, login_required_custom
from patients.models import Patient, Visit, VisitStatus
from billing.models import Payment, PaymentStatus
from audit.models import ChangeRequest, ChangeRequestStatus, AuditLog
import json
from django.utils import timezone


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if user.is_deleted:
                messages.error(request, "Your account has been deactivated.")
                return redirect('login')
            login(request, user)
            AuditLog.objects.create(
                user=user, action='LOGIN', model_name='User',
                object_id=str(user.id), description=f"User {user.username} logged in",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            return redirect('dashboard')
        messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()
    return render(request, 'core/login.html', {'form': form})


def logout_view(request):
    if request.user.is_authenticated:
        AuditLog.objects.create(
            user=request.user, action='LOGOUT', model_name='User',
            object_id=str(request.user.id), description=f"User {request.user.username} logged out",
            ip_address=request.META.get('REMOTE_ADDR')
        )
    logout(request)
    return redirect('login')


@login_required_custom
def dashboard(request):
    user = request.user
    ctx = {'user': user}

    if user.role == Role.ADMIN:
        ctx['total_patients'] = Patient.objects.filter(is_deleted=False).count()
        ctx['total_visits'] = Visit.objects.filter(is_deleted=False).count()
        ctx['active_users'] = User.objects.filter(is_active=True, is_deleted=False).count()
        ctx['pending_requests'] = ChangeRequest.objects.filter(status=ChangeRequestStatus.PENDING).count()
        ctx['recent_patients'] = Patient.objects.filter(is_deleted=False).order_by('-created_at')[:5]
        ctx['pending_changes'] = ChangeRequest.objects.filter(status=ChangeRequestStatus.PENDING)[:5]

    elif user.role == Role.RECEPTIONIST:
        ctx['total_patients'] = Patient.objects.filter(is_deleted=False, registered_by=user).count()
        ctx['today_registrations'] = Patient.objects.filter(
            is_deleted=False, created_at__date=timezone.now().date()).count()
        ctx['pending_visits'] = Visit.objects.filter(is_deleted=False, status=VisitStatus.PENDING).count()
        ctx['recent_patients'] = Patient.objects.filter(is_deleted=False).order_by('-created_at')[:10]

    elif user.role == Role.DOCTOR:
        ctx['my_patients'] = Visit.objects.filter(
            doctor=user, is_deleted=False, status__in=[VisitStatus.PENDING, VisitStatus.IN_PROGRESS]
        ).select_related('patient')
        ctx['total_assigned'] = Visit.objects.filter(doctor=user, is_deleted=False).count()
        ctx['pending'] = Visit.objects.filter(doctor=user, is_deleted=False, status=VisitStatus.PENDING).count()
        ctx['in_progress'] = Visit.objects.filter(doctor=user, is_deleted=False, status=VisitStatus.IN_PROGRESS).count()

    elif user.role == Role.NURSE:
        ctx['pending_triage'] = Visit.objects.filter(
            is_deleted=False, status=VisitStatus.PENDING, triage__isnull=True
        ).select_related('patient')[:10]
        ctx['total_triaged_today'] = Visit.objects.filter(
            is_deleted=False, triage__created_at__date=timezone.now().date()
        ).count()

    elif user.role == Role.ACCOUNTANT:
        from decimal import Decimal
        ctx['pending_payments'] = Payment.objects.filter(is_deleted=False, status=PaymentStatus.PENDING).count()
        ctx['today_revenue'] = Payment.objects.filter(
            is_deleted=False, status=PaymentStatus.PAID,
            created_at__date=timezone.now().date()
        ).values_list('amount_paid', flat=True)
        ctx['today_revenue'] = sum(ctx['today_revenue']) or 0
        ctx['recent_payments'] = Payment.objects.filter(is_deleted=False).order_by('-created_at')[:10]

    elif user.role == Role.LAB_TECHNICIAN:
        from laboratory.models import LabRequest, LabRequestStatus
        ctx['pending_labs'] = LabRequest.objects.filter(
            is_deleted=False, status__in=[LabRequestStatus.PAID, LabRequestStatus.REQUESTED]
        ).select_related('visit__patient')[:10]
        ctx['completed_today'] = LabRequest.objects.filter(
            is_deleted=False, status=LabRequestStatus.COMPLETED,
            updated_at__date=timezone.now().date()
        ).count()

    return render(request, 'core/dashboard.html', ctx)


# ─── USER MANAGEMENT (Admin only) ───────────────────────────────────────────

@admin_required
def user_list(request):
    users = User.objects.filter(is_deleted=False).exclude(id=request.user.id).order_by('role', 'last_name')
    return render(request, 'core/user_list.html', {'users': users})


@admin_required
def user_create(request):
    if request.method == 'POST':
        data = request.POST
        try:
            user = User.objects.create_user(
                username=data['username'],
                password=data['password'],
                first_name=data['first_name'],
                last_name=data['last_name'],
                email=data.get('email', ''),
                role=data['role'],
                phone=data.get('phone', ''),
                created_by=request.user
            )
            AuditLog.objects.create(
                user=request.user, action='CREATE_USER', model_name='User',
                object_id=str(user.id), description=f"Created user {user.username} with role {user.role}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, f"User {user.get_full_name()} created successfully.")
            return redirect('user_list')
        except Exception as e:
            messages.error(request, f"Error creating user: {e}")
    return render(request, 'core/user_form.html', {'roles': Role.choices, 'action': 'Create'})


@admin_required
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk, is_deleted=False)
    if request.method == 'POST':
        data = request.POST
        user.first_name = data.get('first_name', user.first_name)
        user.last_name = data.get('last_name', user.last_name)
        user.email = data.get('email', user.email)
        user.role = data.get('role', user.role)
        user.phone = data.get('phone', user.phone)
        user.save()
        AuditLog.objects.create(
            user=request.user, action='EDIT_USER', model_name='User',
            object_id=str(user.id), description=f"Edited user {user.username}",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, "User updated successfully.")
        return redirect('user_list')
    return render(request, 'core/user_form.html', {'obj': user, 'roles': Role.choices, 'action': 'Edit'})


@admin_required
def user_toggle(request, pk):
    user = get_object_or_404(User, pk=pk, is_deleted=False)
    user.is_active = not user.is_active
    user.save()
    status = "activated" if user.is_active else "deactivated"
    AuditLog.objects.create(
        user=request.user, action='TOGGLE_USER', model_name='User',
        object_id=str(user.id), description=f"User {user.username} {status}",
        ip_address=request.META.get('REMOTE_ADDR')
    )
    messages.success(request, f"User {status} successfully.")
    return redirect('user_list')


@admin_required
def user_reset_password(request, pk):
    user = get_object_or_404(User, pk=pk, is_deleted=False)
    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        if new_password and len(new_password) >= 8:
            user.set_password(new_password)
            user.save()
            AuditLog.objects.create(
                user=request.user, action='RESET_PASSWORD', model_name='User',
                object_id=str(user.id), description=f"Password reset for {user.username}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, f"Password reset for {user.get_full_name()}.")
            return redirect('user_list')
        messages.error(request, "Password must be at least 8 characters.")
    return render(request, 'core/reset_password.html', {'obj': user})


# ─── INSURANCE MANAGEMENT ────────────────────────────────────────────────────

@admin_required
def insurance_list(request):
    insurances = Insurance.objects.filter(is_deleted=False)
    return render(request, 'core/insurance_list.html', {'insurances': insurances})


@admin_required
def insurance_create(request):
    if request.method == 'POST':
        data = request.POST
        try:
            ins = Insurance.objects.create(
                name=data['name'],
                coverage_percentage=data['coverage_percentage'],
                created_by=request.user
            )
            AuditLog.objects.create(
                user=request.user, action='CREATE_INSURANCE', model_name='Insurance',
                object_id=str(ins.id), description=f"Created insurance {ins.name}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, f"Insurance provider '{ins.name}' created.")
            return redirect('insurance_list')
        except Exception as e:
            messages.error(request, f"Error: {e}")
    return render(request, 'core/insurance_form.html', {'action': 'Create'})


@admin_required
def insurance_edit(request, pk):
    ins = get_object_or_404(Insurance, pk=pk, is_deleted=False)
    if request.method == 'POST':
        ins.name = request.POST.get('name', ins.name)
        ins.coverage_percentage = request.POST.get('coverage_percentage', ins.coverage_percentage)
        ins.is_active = 'is_active' in request.POST
        ins.save()
        messages.success(request, "Insurance updated.")
        return redirect('insurance_list')
    return render(request, 'core/insurance_form.html', {'obj': ins, 'action': 'Edit'})
