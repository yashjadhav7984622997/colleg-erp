import json
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.db.models import Count, Sum
from apps.accounts.decorators import login_required_custom
from apps.students.models import Student
from apps.faculty.models import Faculty
from apps.academics.models import Course, Subject
from apps.attendance.models import Attendance
from apps.assignments.models import Assignment, AssignmentSubmission
from apps.examinations.models import Examination, Result
from apps.fees.models import Fee, FeePayment


@login_required_custom
def dashboard_index(request):
    user = request.user
    if user.is_admin_role:
        return redirect('dashboard:admin')
    elif user.is_faculty_role:
        return redirect('dashboard:faculty')
    elif user.is_student_role:
        return redirect('dashboard:student')
    return redirect('accounts:login')


@login_required_custom
def admin_dashboard(request):
    if not request.user.is_admin_role:
        return redirect('dashboard:index')
    
    today = timezone.now().date()
    
    # Stats
    total_students = Student.objects.count()
    active_students = Student.objects.filter(user__is_active=True).count()
    total_faculty = Faculty.objects.count()
    total_courses = Course.objects.filter(is_active=True).count()
    total_subjects = Subject.objects.count()
    total_assignments = Assignment.objects.count()
    total_exams = Examination.objects.count()
    today_attendance = Attendance.objects.filter(attendance_date=today).count()
    pending_fees = Fee.objects.count()
    
    # Chart data: students per course
    course_data = Course.objects.filter(is_active=True).annotate(
        student_count=Count('students')
    ).values('course_name', 'student_count')
    chart_course_labels = json.dumps([c['course_name'] for c in course_data])
    chart_course_data = json.dumps([c['student_count'] for c in course_data])
    
    # Chart data: attendance overview (last 7 days)
    from datetime import timedelta
    dates = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
    present_counts = []
    absent_counts = []
    for d in dates:
        present_counts.append(Attendance.objects.filter(attendance_date=d, status__in=['PRESENT', 'LATE']).count())
        absent_counts.append(Attendance.objects.filter(attendance_date=d, status='ABSENT').count())
    chart_att_labels = json.dumps([str(d) for d in dates])
    chart_att_present = json.dumps(present_counts)
    chart_att_absent = json.dumps(absent_counts)
    
    context = {
        'total_students': total_students,
        'active_students': active_students,
        'total_faculty': total_faculty,
        'total_courses': total_courses,
        'total_subjects': total_subjects,
        'total_assignments': total_assignments,
        'total_exams': total_exams,
        'today_attendance': today_attendance,
        'pending_fees': pending_fees,
        'chart_course_labels': chart_course_labels,
        'chart_course_data': chart_course_data,
        'chart_att_labels': chart_att_labels,
        'chart_att_present': chart_att_present,
        'chart_att_absent': chart_att_absent,
        'title': 'Admin Dashboard',
    }
    return render(request, 'admin_panel/dashboard.html', context)


@login_required_custom
def faculty_dashboard(request):
    if not request.user.is_faculty_role:
        return redirect('dashboard:index')
    
    faculty = get_object_or_404(Faculty, user=request.user)
    today = timezone.now().date()
    
    assigned_subjects = faculty.subjects.select_related('course').all()
    subject_ids = assigned_subjects.values_list('id', flat=True)
    
    # Students in assigned subjects
    from django.db.models import Q
    assigned_students = Student.objects.filter(
        course__subjects__in=subject_ids
    ).distinct()
    
    today_attendance_count = Attendance.objects.filter(
        marked_by=faculty, attendance_date=today
    ).count()
    
    pending_assignments = Assignment.objects.filter(
        assigned_by=faculty,
        due_date__gte=today
    ).count()
    
    upcoming_exams = Examination.objects.filter(
        subject__in=subject_ids,
        exam_date__gte=today
    ).count()
    
    # Chart: attendance per subject (this month)
    import json
    from datetime import timedelta
    att_labels = []
    att_data = []
    for subj in assigned_subjects:
        total = Attendance.objects.filter(subject=subj).count()
        present = Attendance.objects.filter(subject=subj, status__in=['PRESENT', 'LATE']).count()
        att_labels.append(subj.subject_code)
        att_data.append(round((present / total * 100), 1) if total > 0 else 0)
    
    context = {
        'faculty': faculty,
        'assigned_subjects': assigned_subjects,
        'assigned_subjects_count': assigned_subjects.count(),
        'assigned_students_count': assigned_students.count(),
        'today_attendance_count': today_attendance_count,
        'pending_assignments': pending_assignments,
        'upcoming_exams': upcoming_exams,
        'chart_att_labels': json.dumps(att_labels),
        'chart_att_data': json.dumps(att_data),
        'title': 'Faculty Dashboard',
    }
    return render(request, 'faculty/dashboard.html', context)


@login_required_custom
def student_dashboard(request):
    if not request.user.is_student_role:
        return redirect('dashboard:index')
    
    student = get_object_or_404(Student, user=request.user)
    today = timezone.now().date()
    
    # Subjects for student
    subjects = Subject.objects.filter(
        course=student.course, semester=student.semester
    )
    
    # Attendance
    attendances = Attendance.objects.filter(student=student)
    total_sessions = attendances.count()
    total_present = attendances.filter(status__in=['PRESENT', 'LATE']).count()
    attendance_pct = round((total_present / total_sessions * 100), 1) if total_sessions > 0 else None
    
    # Assignments
    assignments = Assignment.objects.filter(
        subject__course=student.course,
        subject__semester=student.semester
    )
    total_assignments = assignments.count()
    submitted_ids = AssignmentSubmission.objects.filter(student=student).values_list('assignment_id', flat=True)
    pending_assignments = assignments.exclude(id__in=submitted_ids).filter(due_date__gte=today).count()
    
    # Upcoming exams
    upcoming_exams = Examination.objects.filter(
        subject__in=subjects,
        exam_date__gte=today,
        is_published=True
    ).count()
    
    # Fee status
    fees = Fee.objects.filter(student=student)
    total_fee = sum(f.total_fee for f in fees)
    total_paid_fee = sum(f.total_paid for f in fees)
    pending_fee = total_fee - total_paid_fee
    
    # Chart data: subject-wise attendance
    import json
    att_labels = []
    att_data = []
    for subj in subjects:
        total = Attendance.objects.filter(student=student, subject=subj).count()
        present = Attendance.objects.filter(student=student, subject=subj, status__in=['PRESENT', 'LATE']).count()
        att_labels.append(subj.subject_code)
        att_data.append(round((present / total * 100), 1) if total > 0 else 0)
    
    context = {
        'student': student,
        'subjects_count': subjects.count(),
        'attendance_pct': attendance_pct,
        'total_assignments': total_assignments,
        'pending_assignments': pending_assignments,
        'upcoming_exams': upcoming_exams,
        'total_fee': total_fee,
        'total_paid_fee': total_paid_fee,
        'pending_fee': pending_fee,
        'chart_att_labels': json.dumps(att_labels),
        'chart_att_data': json.dumps(att_data),
        'title': 'Student Dashboard',
    }
    return render(request, 'student/dashboard.html', context)
