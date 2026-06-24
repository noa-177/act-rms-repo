# ACT Research Management System (ACT-RMS)

> A full-featured Research Lifecycle Management System built with
> Django 6, Bootstrap 5, and Python 3.13.
> Developed for American College of Technology.

---

## Features

| Module | Description |
|--------|-------------|
| User Management | 5 roles, email verification, admin approval |
| Proposal Management | Submission, versioning, examiner review |
| Defense Scheduling | Proposal + final defense with results |
| Progress Tracking | Milestone-based research timeline |
| Plagiarism Detection | TF-IDF + N-gram similarity engine |
| Thesis Repository | Read-only secure viewer, no download |
| Notifications | In-system + email notifications |
| Analytics | Charts, reports, CSV exports |
| Audit Trail | Full activity logging |

---

## Tech Stack

- **Backend:** Django 6.0, Python 3.13
- **Frontend:** Bootstrap 5.3, Chart.js 4, Bootstrap Icons
- **Database:** SQLite (dev) / PostgreSQL (prod)
- **Storage:** Local filesystem / S3-compatible

---

## Quick Start

### 1. Clone & Setup

```bash
git clone https://github.com/your-org/act-rms.git
cd act-rms
python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your settings
```

### 3. Database Setup

```bash
python manage.py makemigrations accounts
python manage.py makemigrations repository
python manage.py makemigrations plagiarism
python manage.py makemigrations proposals
python manage.py makemigrations defense
python manage.py makemigrations progress
python manage.py makemigrations notifications
python manage.py makemigrations analytics
python manage.py migrate
```

### 4. Create Admin & Seed Data

```bash
# Create superuser
python manage.py createsuperuser

# Fix superuser for new auth system
python manage.py shell -c "
from accounts.models import User
u = User.objects.get(is_superuser=True)
u.is_email_verified = True
u.is_approved = True
u.role = 'admin'
u.save()
print('Fixed:', u.email)
"

# Seed sample data
python manage.py seed_data
```

### 5. Run

```bash
python manage.py collectstatic --noinput
python manage.py runserver
```

Open: http://127.0.0.1:8000

---

## Default Login Credentials (after seed_data)

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@act.edu.et | Admin@1234 |
| Advisor | advisor@act.edu.et | Advisor@1234 |
| Examiner | examiner@act.edu.et | Examiner@1234 |
| Student | student@act.edu.et | Student@1234 |

---

## Project Structure