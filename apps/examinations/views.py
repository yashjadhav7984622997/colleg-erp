from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django import forms as django_forms
from apps.accounts.decorators import admin_required, faculty_required, login_required_custom
from apps.faculty.models import Faculty
from apps.students.models import Student
from apps.academics.models import Subject, Course
from .models import Examination, Result


# ─────────────────────────────────────────────────────────────────────────────
# Forms
# ─────────────────────────────────────────────────────────────────────────────

class ExaminationForm(django_forms.ModelForm):
    class Meta:
        model  = Examination
        fields = ['exam_name', 'exam_type', 'subject', 'exam_date',
                  'maximum_marks', 'academic_year', 'is_published']
        widgets = {
            'exam_name':      django_forms.TextInput(attrs={'class': 'form-control'}),
            'exam_type':      django_forms.Select(attrs={'class': 'form-select'}),
            'subject':        django_forms.Select(attrs={'class': 'form-select'}),
            'exam_date':      django_forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'maximum_marks':  django_forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'academic_year':  django_forms.TextInput(attrs={'class': 'form-control', 'placeholder': '2024-25'}),
            'is_published':   django_forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, faculty=None, is_admin=False, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if faculty:
            self.fields['subject'].queryset = faculty.subjects.select_related('course').all()
        elif is_admin:
            self.fields['subject'].queryset = Subject.objects.select_related('course').all()
        else:
            self.fields['subject'].queryset = Subject.objects.none()


# ─────────────────────────────────────────────────────────────────────────────
# Admin views
# ─────────────────────────────────────────────────────────────────────────────

@admin_required
def examination_list(request):
    exams = Examination.objects.select_related('subject__course').all().order_by('-exam_date')

    subject_id = request.GET.get('subject', '')
    course_id  = request.GET.get('course', '')
    if subject_id:
        exams = exams.filter(subject_id=subject_id)
    if course_id:
        exams = exams.filter(subject__course_id=course_id)

    paginator = Paginator(exams, 15)
    page      = paginator.get_page(request.GET.get('page', 1))

    subjects = Subject.objects.select_related('course').all()
    courses  = Course.objects.filter(is_active=True)

    return render(request, 'admin_panel/examinations/list.html', {
        'exams': page, 'subjects': subjects, 'courses': courses,
        'title': 'Examinations',
    })


@admin_required
def examination_create(request):
    form = ExaminationForm(is_admin=True, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Examination created successfully.')
        return redirect('examinations:list')
    return render(request, 'admin_panel/examinations/form.html', {
        'form': form, 'title': 'Create Examination',
    })


@admin_required
def examination_edit(request, pk):
    exam = get_object_or_404(Examination, pk=pk)
    form = ExaminationForm(is_admin=True, data=request.POST or None, instance=exam)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Examination updated.')
        return redirect('examinations:list')
    return render(request, 'admin_panel/examinations/form.html', {
        'form': form, 'exam': exam, 'title': 'Edit Examination',
    })


@admin_required
def result_list(request, exam_id):
    exam    = get_object_or_404(Examination, pk=exam_id)
    results = Result.objects.filter(examination=exam).select_related('student').order_by('student__full_name')
    return render(request, 'admin_panel/examinations/results.html', {
        'exam': exam, 'results': results,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Enter results — Faculty AND Admin
# ─────────────────────────────────────────────────────────────────────────────

@login_required_custom
def enter_results(request, exam_id):
    if not (request.user.is_faculty_role or request.user.is_admin_role):
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')

    exam    = get_object_or_404(Examination.objects.select_related('subject__course'), pk=exam_id)
    faculty = None

    # Faculty authorization check
    if request.user.is_faculty_role:
        faculty = Faculty.objects.filter(user=request.user).first()
        if not faculty:
            messages.error(request, 'Faculty profile not found.')
            return redirect('examinations:list')
        if exam.subject.assigned_faculty != faculty:
            messages.error(request, 'You are not authorized to enter results for this examination.')
            return redirect('examinations:list')

    students = Student.objects.filter(
        course=exam.subject.course,
        semester=exam.subject.semester,
        user__is_active=True,
    ).order_by('full_name')

    if request.method == 'POST':
        errors = []
        updates = []

        for student in students:
            marks_str = request.POST.get(f'marks_{student.pk}', '').strip()
            remarks   = request.POST.get(f'remarks_{student.pk}', '').strip()
            status    = request.POST.get(f'status_{student.pk}', '').strip()   # AB, W etc.

            if marks_str == '' and status == '':
                continue   # nothing entered for this student

            if status in ('AB', 'W'):
                # Absent or Withheld — no numeric marks
                updates.append((student, None, status, remarks))
                continue

            try:
                marks = Decimal(marks_str)
            except (InvalidOperation, ValueError):
                errors.append(f'Invalid marks for {student.full_name}.')
                continue

            if marks < 0:
                errors.append(f'Marks cannot be negative for {student.full_name}.')
                continue
            if marks > exam.maximum_marks:
                errors.append(f'Marks exceed maximum ({exam.maximum_marks}) for {student.full_name}.')
                continue

            updates.append((student, marks, None, remarks))

        if errors:
            for e in errors:
                messages.error(request, e)
        else:
            try:
                with transaction.atomic():
                    for student, marks, special_grade, remarks in updates:
                        result, created = Result.objects.get_or_create(
                            examination=exam,
                            student=student,
                            defaults={
                                'obtained_marks': marks,
                                'grade':          special_grade or '',
                                'remarks':        remarks,
                                'entered_by':     faculty,
                            },
                        )
                        if not created:
                            result.obtained_marks = marks
                            result.remarks        = remarks
                            result.entered_by     = faculty
                            if special_grade:
                                result.grade = special_grade
                            else:
                                result.grade = result.calculate_grade() if marks is not None else ''
                            result.save()
                        elif created and marks is not None:
                            result.grade = result.calculate_grade()
                            result.save()

                messages.success(request, f'Results saved for {len(updates)} student(s).')
                return redirect('examinations:results', exam_id=exam_id)
            except Exception as exc:
                messages.error(request, f'Error saving results: {exc}')

    existing       = {r.student_id: r for r in Result.objects.filter(examination=exam)}
    students_data  = [{'student': s, 'result': existing.get(s.pk)} for s in students]

    return render(request, 'faculty/examinations/enter_results.html', {
        'exam': exam, 'students_data': students_data,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Student: view own results
# ─────────────────────────────────────────────────────────────────────────────

@login_required_custom
def student_results(request):
    if not request.user.is_student_role:
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')

    student = get_object_or_404(Student, user=request.user)
    results = Result.objects.filter(
        student=student,
        examination__is_published=True,
    ).select_related('examination__subject__course').order_by('-examination__exam_date')

    return render(request, 'student/results.html', {
        'results': results, 'title': 'My Results',
    })
