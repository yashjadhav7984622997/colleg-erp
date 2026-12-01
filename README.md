# College Management System (College ERP)

A complete, role-based College ERP web application built with Django and SQLite for MCA final-year academic project.

## Features

- **Admin**: Manage students, faculty, courses, subjects, attendance, examinations, results, fees
- **Faculty**: Mark attendance, create assignments, evaluate submissions, enter exam marks
- **Student**: View profile, attendance, assignments, results, fee status

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, Bootstrap 5, Bootstrap Icons, Chart.js |
| Backend | Python 3, Django |
| Database | SQLite |
| Auth | Django Authentication (custom User model) |

## Setup Instructions

### 1. Clone / extract the project

```
cd "student management"
```

### 2. Create virtual environment

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate    # Linux/Mac
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
copy .env.example .env
# Edit .env with your SECRET_KEY if needed
```

### 5. Apply migrations

```bash
python manage.py migrate
```

### 6. Load demo data

```bash
python manage.py seed_demo_data
```

### 7. Run the development server

```bash
python manage.py runserver
```

Open http://127.0.0.1:8000 in your browser.

## Demo Credentials

| Role | Username | Password |
|------|----------|----------|
| Admin | `admin` | `Admin@123` |
| Faculty | `faculty1` | `Faculty@123` |
| Faculty | `faculty2` | `Faculty@123` |
| Student | `student1` | `Student@123` |
| Student | `student2` .. `student10` | `Student@123` |

## Project Structure

```
college_erp/          # Django project config
apps/
  accounts/           # Custom User model, login/logout
  students/           # Student CRUD
  faculty/            # Faculty CRUD
  academics/          # Courses and Subjects
  attendance/         # Attendance marking and tracking
  assignments/        # Assignment lifecycle
  examinations/       # Exams and results
  fees/               # Fee records and payments
  dashboard/          # Role-specific dashboards
templates/            # HTML templates
static/               # CSS, JS, images
media/                # Uploaded files
```

## Architecture

- Modular Django apps, one responsibility each
- Custom User model with ADMIN / FACULTY / STUDENT roles
- Server-side role + object-level authorization on every view
- CSRF protection, password hashing, ORM parameterization
- Atomic transactions for multi-record operations
- Post-Redirect-Get pattern on all form submissions

## Grading Policy

| Percentage | Grade |
|------------|-------|
| ≥ 90 | O |
| ≥ 80 | A+ |
| ≥ 70 | A |
| ≥ 60 | B+ |
| ≥ 55 | B |
| ≥ 50 | C |
| ≥ 40 | D |
| < 40 | F |

## Attendance Policy

- PRESENT and LATE both count as present for percentage calculation
- Formula: (Present + Late) / Total Sessions × 100
- Shows N/A when no sessions are recorded

## Known Limitations

- No email notifications
- No payment gateway integration (manual payment recording only)
- File storage is local (use cloud storage for production)
- No real-time features

## Production Notes

Before deploying to production:
1. Set `DEBUG=False` in `.env`
2. Set a strong `SECRET_KEY` (50+ characters)
3. Configure `ALLOWED_HOSTS` with your domain
4. Use a production-grade web server (Gunicorn + Nginx)
5. Configure proper media file serving (not Django's development server)
6. Enable HTTPS and set `SESSION_COOKIE_SECURE=True`
