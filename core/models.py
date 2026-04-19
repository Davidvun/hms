from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    ADMIN = 'admin', 'Admin'
    RECEPTIONIST = 'receptionist', 'Receptionist'
    ACCOUNTANT = 'accountant', 'Accountant'
    NURSE = 'nurse', 'Nurse'
    DOCTOR = 'doctor', 'Doctor'
    LAB_TECHNICIAN = 'lab_technician', 'Lab Technician'


class User(AbstractUser):
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.RECEPTIONIST)
    phone = models.CharField(max_length=20, blank=True)
    is_deleted = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='created_users'
    )

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_role_display()})"

    @property
    def is_admin(self):
        return self.role == Role.ADMIN

    @property
    def is_doctor(self):
        return self.role == Role.DOCTOR

    @property
    def is_nurse(self):
        return self.role == Role.NURSE

    @property
    def is_receptionist(self):
        return self.role == Role.RECEPTIONIST

    @property
    def is_accountant(self):
        return self.role == Role.ACCOUNTANT

    @property
    def is_lab_technician(self):
        return self.role == Role.LAB_TECHNICIAN


class Insurance(models.Model):
    name = models.CharField(max_length=100, unique=True)
    coverage_percentage = models.DecimalField(
        max_digits=5, decimal_places=2,
        help_text="Percentage the PATIENT pays (e.g. 10 means patient pays 10%)"
    )
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='insurances_created')

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} (patient pays {self.coverage_percentage}%)"
