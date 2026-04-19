# MediCore HMS — Hospital Management System

A production-ready Django-based Hospital Management System with role-based access control, audit logging, insurance management, and an edit/delete approval workflow.

---

## Tech Stack

- **Backend:** Django 5.x (Python 3.11+)
- **Frontend:** Tailwind CSS via CDN (Django templates)
- **Database:** SQLite (dev) — easily swappable to PostgreSQL for production
- **Timezone:** Africa/Kigali (RWF currency)

---

## Quick Start

### 1. Clone / copy the project

```bash
cd hms/
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate          # Linux / macOS
venv\Scripts\activate             # Windows
```

### 3. Install dependencies

```bash
pip install django
```

### 4. Apply database migrations

```bash
python manage.py migrate
```

### 5. Seed demo data (users, insurance, patients)

```bash
python seed_data.py
```

### 6. Run the development server

```bash
python manage.py runserver
```

Visit: **http://127.0.0.1:8000/**

---

## Login Credentials

| Role            | Username         | Password    |
|-----------------|------------------|-------------|
| Admin           | `admin`          | `Admin@1234`|
| Receptionist    | `receptionist1`  | `Pass@1234` |
| Accountant      | `accountant1`    | `Pass@1234` |
| Nurse           | `nurse1`         | `Pass@1234` |
| Doctor          | `doctor1`        | `Pass@1234` |
| Lab Technician  | `labtech1`       | `Pass@1234` |

---

## Project Structure

```
hms/
├── hms/                    # Django project config (settings, urls, wsgi)
├── core/                   # Users, Insurance, Auth, Middleware, Decorators
├── patients/               # Patient registration, Visit management
├── billing/                # Payments, Receipts, Insurance calculation
├── clinical/               # Triage (Nurse), Consultation (Doctor)
├── laboratory/             # Lab requests & results
├── admissions/             # Ward admissions & discharge
├── audit/                  # ChangeRequest approval system + AuditLog
├── templates/              # All HTML templates (role-aware)
├── seed_data.py            # Demo data seeder
└── manage.py
```

---

## Patient Flow

```
Register → Consultation Payment → Nurse Triage → Doctor Consultation
        → Lab Payment → Lab Test → Doctor Review
        → Admission (optional) → Final Payment → Discharge
```

---

## Role Permissions Summary

| Feature                  | Admin | Receptionist | Accountant | Nurse | Doctor | Lab Tech |
|--------------------------|:-----:|:------------:|:----------:|:-----:|:------:|:--------:|
| Register patients        | ✓     | ✓            |            |       |        |          |
| Create visits            | ✓     | ✓            |            |       |        |          |
| View all patients        | ✓     | ✓            |            | ✓     |        |          |
| View assigned patients   | ✓     |              |            |       | ✓      |          |
| Record triage            | ✓     |              |            | ✓     |        |          |
| Write consultation       | ✓     |              |            |       | ✓      |          |
| Request lab tests        | ✓     |              |            |       | ✓      |          |
| Upload lab results       | ✓     |              |            |       |        | ✓        |
| Process payments         | ✓     |              | ✓          |       |        |          |
| Admit / discharge        | ✓     |              |            |       | ✓      |          |
| Manage users             | ✓     |              |            |       |        |          |
| Manage insurance         | ✓     |              |            |       |        |          |
| Approve edit/delete      | ✓     |              |            |       |        |          |
| View audit logs          | ✓     |              |            |       |        |          |

---

## Insurance Logic

- If **no insurance**: patient pays **100%**
- If **insurance exists**: patient pays `coverage_percentage`%, insurance pays the rest

Example — RSSB (patient pays 10%):
```
Total:       10,000 RWF
Patient:      1,000 RWF (10%)
Insurance:    9,000 RWF (90%)
```

---

## Edit / Delete Approval System

1. Any eligible user submits an **edit** or **delete** request with a reason
2. The request is saved as a `ChangeRequest` with `status=pending`
3. Admin reviews: **before / after** data displayed side by side
4. On **Approve** → changes applied immediately (soft delete or field update)
5. On **Reject** → record unchanged, request marked rejected
6. All requests are **permanently stored** for audit trail

---

## Security Features

- Role-based access enforced **server-side** via `@role_required` decorator
- Doctors only see **their assigned patients** (DB-level filtering)
- Accountants **cannot** access clinical data
- Lab Technicians **cannot** access financial data
- Soft delete — records are never permanently removed
- Full audit log: every login, logout, create, edit, approve is logged with IP
- CSRF protection on all forms
- Session-based authentication with configurable timeout

---

## Production Checklist

Before going live, update `hms/settings.py`:

```python
DEBUG = False
SECRET_KEY = 'your-strong-random-secret-key'
ALLOWED_HOSTS = ['yourdomain.com']

# Switch to PostgreSQL
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'hms_db',
        'USER': 'hms_user',
        'PASSWORD': 'strongpassword',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}

# Security headers
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
```

Install production dependencies:
```bash
pip install gunicorn psycopg2-binary whitenoise
python manage.py collectstatic
gunicorn hms.wsgi:application --bind 0.0.0.0:8000
```
