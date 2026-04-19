from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from core.models import Role
from core.decorators import role_required, login_required_custom
from audit.models import AuditLog
from patients.models import Visit, Patient
from .models import Payment, PaymentType, PaymentMethod, PaymentStatus


@role_required('accountant', 'admin')
def payment_list(request):
    payments = Payment.objects.filter(is_deleted=False).select_related(
        'visit__patient', 'processed_by'
    ).order_by('-created_at')
    return render(request, 'billing/payment_list.html', {'payments': payments})


@role_required('accountant', 'admin')
def payment_create(request, visit_pk):
    visit = get_object_or_404(Visit, pk=visit_pk, is_deleted=False)
    if request.method == 'POST':
        data = request.POST
        try:
            payment = Payment(
                visit=visit,
                payment_type=data['payment_type'],
                payment_method=data['payment_method'],
                total_amount=data['total_amount'],
                patient_pays=0,  # will be calculated in save()
                notes=data.get('notes', ''),
                processed_by=request.user
            )
            payment.save()
            AuditLog.objects.create(
                user=request.user, action='CREATE_PAYMENT', model_name='Payment',
                object_id=str(payment.id),
                description=f"Created payment {payment.receipt_number} for visit {visit_pk}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, f"Payment created. Receipt: {payment.receipt_number}")
            return redirect('payment_receipt', pk=payment.pk)
        except Exception as e:
            messages.error(request, f"Error: {e}")

    ctx = {
        'visit': visit,
        'payment_types': PaymentType.choices,
        'payment_methods': PaymentMethod.choices,
    }
    return render(request, 'billing/payment_form.html', ctx)


@role_required('accountant', 'admin')
def payment_confirm(request, pk):
    payment = get_object_or_404(Payment, pk=pk, is_deleted=False)
    if request.method == 'POST':
        amount_paid = request.POST.get('amount_paid')
        payment.amount_paid = amount_paid
        payment.status = PaymentStatus.PAID
        payment.save()
        AuditLog.objects.create(
            user=request.user, action='CONFIRM_PAYMENT', model_name='Payment',
            object_id=str(payment.id), description=f"Payment {payment.receipt_number} confirmed",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, "Payment confirmed.")
        return redirect('payment_receipt', pk=payment.pk)
    return render(request, 'billing/payment_confirm.html', {'payment': payment})


@login_required_custom
def payment_receipt(request, pk):
    payment = get_object_or_404(Payment, pk=pk, is_deleted=False)
    user = request.user
    # Only accountants, admin, and the patient's doctor can see receipts
    if user.role not in [Role.ACCOUNTANT, Role.ADMIN]:
        if user.role == Role.DOCTOR and payment.visit.doctor != user:
            messages.error(request, "Access denied.")
            return redirect('dashboard')
    return render(request, 'billing/receipt.html', {'payment': payment})


@role_required('accountant', 'admin')
def billing_dashboard(request):
    from decimal import Decimal
    from django.utils import timezone
    payments = Payment.objects.filter(is_deleted=False)
    total_revenue = sum(p.amount_paid for p in payments.filter(status=PaymentStatus.PAID))
    pending_count = payments.filter(status=PaymentStatus.PENDING).count()
    today_revenue = sum(
        p.amount_paid for p in payments.filter(
            status=PaymentStatus.PAID, created_at__date=timezone.now().date()
        )
    )
    ctx = {
        'total_revenue': total_revenue,
        'pending_count': pending_count,
        'today_revenue': today_revenue,
        'recent_payments': payments.order_by('-created_at')[:20],
    }
    return render(request, 'billing/dashboard.html', ctx)
