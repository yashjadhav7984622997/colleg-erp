from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from django.core.paginator import Paginator
from apps.accounts.decorators import admin_required, faculty_required, login_required_custom
from apps.faculty.models import Faculty
from apps.students.models import Student
from apps.academics.models import Subject
from .models import Attendance
from .forms import AttendanceFilterForm


def _resolve_marker(request):
    """
    Return a Faculty instance to use as 'marked_by'.
    Admin uses a system/proxy faculty or the subject's assigned faculty.
    Faculty uses their own profile.
    """
    if request.user.is_faculty_role:
        return Faculty.objects.filter(user=request.user).first()
    return None  # Admin path resolves marker per-subject below


# ─────────────────────────────────────────────────────────────────────────────
# Mark attendance  — Faculty AND Admin
# ─────────────────────────────────────────────────────────────────────────────

@login_required_custom
def mark_attendance(request):
    if not (request.user.is_faculty_role or request.user.is_admin_role):
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')

    is_admin = request.user.is_admin_role
    faculty  = _resolve_marker(request)   # None for admin

    subject         = None
    attendance_date = None
    students        = []
    existing        = {}

    form = AttendanceFilterForm(
        faculty=faculty,
        is_admin=is_admin,
        data=request.GET or None,
    )

    if form.is_valid():
        subject         = form.cleaned_data['subject']
        attendance_date = form.cleaned_data['attendance_date']

        # Faculty: verify they own this subject
        if faculty and subject.assigned_faculty != faculty:
            messages.error(request, 'You are not assigned to this subject.')
            form = AttendanceFilterForm(faculty=faculty, is_admin=is_admin)
            return render(request, 'faculty/attendance_mark.html', {
                'form': form, 'title': 'Mark Attendance',
            })

        # Eligible students
        students = Student.objects.filter(
            course=subject.course,
            semester=subject.semester,
            user__is_active=True,
        ).order_by('full_name')

        # Existing records for this subject+date
        existing = {
            a.student_id: a
            for a in Attendance.objects.filter(subject=subject, attendance_date=attendance_date)
        }

        if request.method == 'POST' and 'save_attendance' in request.POST:
            # Determine marker
            if faculty:
                marker = faculty
            else:
                # Admin: use subject's assigned faculty as marker, or first active faculty
                marker = subject.assigned_faculty or Faculty.objects.filter(user__is_active=True).first()
                if not marker:
                    messages.error(request, 'No faculty exists to record as marker. Add faculty first.')
                    return redirect('attendance:mark')

            errors  = []
            records = []

            for student in students:
                status = request.POST.get(f'status_{student.pk}', '').strip()
                if status not in ('PRESENT', 'ABSENT', 'LATE'):
                    errors.append(f'Invalid status for {student.full_name}.')
                    continue
                records.append((student, status, request.POST.get(f'remarks_{student.pk}', '').strip()))

            if errors:
                for e in errors:
                    messages.error(request, e)
            else:
                try:
                    with transaction.atomic():
                        for student, status, remarks in records:
                            Attendance.objects.update_or_create(
                                student=student,
                                subject=subject,
                                attendance_date=attendance_date,
                                defaults={
                                    'status': status,
                                    'marked_by': marker,
                                    'remarks': remarks,
                                },
                            )
                    messages.success(
                        request,
                        f'Attendance saved for {len(records)} student(s) on {attendance_date}.'
                    )
                    return redirect('attendance:mark')
                except Exception as exc:
                    messages.error(request, f'Error saving attendance: {exc}')

    context = {
        'form':            form,
        'subject':         subject,
        'attendance_date': attendance_date,
        'students':        students,
        'existing':        existing,
        'is_admin':        is_admin,
        'title':           'Mark Attendance',
    }
    return render(request, 'faculty/attendance_mark.html', context)


# ─────────────────────────────────────────────────────────────────────────────
# Admin: view all attendance records
# ─────────────────────────────────────────────────────────────────────────────

@admin_required
def attendance_admin_list(request):
    attendances = Attendance.objects.select_related(
        'student__course', 'subject__course', 'marked_by'
    ).all().order_by('-attendance_date')

    subject_id  = request.GET.get('subject', '')
    date_filter = request.GET.get('date', '')
    student_id  = request.GET.get('student', '')
    status_f    = request.GET.get('status', '')

    if subject_id:
        attendances = attendances.filter(subject_id=subject_id)
    if date_filter:
        attendances = attendances.filter(attendance_date=date_filter)
    if student_id:
        attendances = attendances.filter(student_id=student_id)
    if status_f:
        attendances = attendances.filter(status=status_f)

    paginator = Paginator(attendances, 20)
    page = paginator.get_page(request.GET.get('page', 1))

    subjects  = Subject.objects.select_related('course').all()
    students  = Student.objects.select_related('course').filter(user__is_active=True).order_by('full_name')

    return render(request, 'admin_panel/attendance/list.html', {
        'attendances': page,
        'subjects':    subjects,
        'students':    students,
        'title':       'Attendance Records',
    })


# ─────────────────────────────────────────────────────────────────────────────
# Student: own attendance
# ─────────────────────────────────────────────────────────────────────────────

@login_required_custom
def student_attendance(request):
    if not request.user.is_student_role:
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')

    student    = get_object_or_404(Student, user=request.user)
    all_att    = Attendance.objects.filter(student=student).select_related('subject').order_by('-attendance_date')

    # Subject-wise summary
    summary = {}
    for a in all_att:
        code = a.subject.subject_code
        if code not in summary:
            summary[code] = {
                'name': a.subject.subject_name,
                'total': 0, 'present': 0, 'absent': 0, 'late': 0,
            }
        summary[code]['total'] += 1
        if a.status == 'PRESENT':
            summary[code]['present'] += 1
        elif a.status == 'ABSENT':
            summary[code]['absent'] += 1
        elif a.status == 'LATE':
            summary[code]['late'] += 1

    for code in summary:
        t = summary[code]['total']
        p = summary[code]['present'] + summary[code]['late']   # LATE = present
        summary[code]['percentage'] = round(p / t * 100, 1) if t > 0 else None

    total_sessions = all_att.count()
    total_present  = all_att.filter(status__in=['PRESENT', 'LATE']).count()
    total_absent   = all_att.filter(status='ABSENT').count()
    total_late     = all_att.filter(status='LATE').count()
    overall_pct    = round(total_present / total_sessions * 100, 1) if total_sessions > 0 else None

    paginator = Paginator(all_att, 20)
    page      = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'student/attendance.html', {
        'attendances':     page,
        'subject_summary': summary,
        'total_sessions':  total_sessions,
        'total_present':   total_present,
        'total_absent':    total_absent,
        'total_late':      total_late,
        'overall_percentage': overall_pct,
        'title': 'My Attendance',
    })
