import os
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator
from django.utils import timezone
from django.db.models import Q
from django import forms as django_forms
from apps.accounts.decorators import admin_required, faculty_required, login_required_custom
from apps.faculty.models import Faculty
from apps.students.models import Student
from apps.academics.models import Subject, Course
from .models import Assignment, AssignmentSubmission


# ─────────────────────────────────────────────────────────────────────────────
# Forms
# ─────────────────────────────────────────────────────────────────────────────

class AssignmentForm(django_forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ['title', 'description', 'subject', 'assigned_date', 'due_date',
                  'allow_resubmission', 'max_marks', 'attachment']
        widgets = {
            'title':              django_forms.TextInput(attrs={'class': 'form-control'}),
            'description':        django_forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'subject':            django_forms.Select(attrs={'class': 'form-select'}),
            'assigned_date':      django_forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'due_date':           django_forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'allow_resubmission': django_forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'max_marks':          django_forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'attachment':         django_forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, faculty=None, is_admin=False, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['attachment'].required = False
        if faculty:
            # Faculty sees only their own subjects
            self.fields['subject'].queryset = faculty.subjects.select_related('course').all()
        elif is_admin:
            # Admin sees all subjects
            self.fields['subject'].queryset = Subject.objects.select_related('course').all()
        else:
            self.fields['subject'].queryset = Subject.objects.none()

    def clean(self):
        cleaned = super().clean()
        assigned_date = cleaned.get('assigned_date')
        due_date      = cleaned.get('due_date')
        if assigned_date and due_date and due_date < assigned_date:
            self.add_error('due_date', 'Due date cannot be earlier than the assigned date.')
        return cleaned

    def clean_attachment(self):
        f = self.cleaned_data.get('attachment')
        if f and hasattr(f, 'name'):
            from django.conf import settings
            ext = os.path.splitext(f.name)[1].lower()
            if ext not in settings.ALLOWED_DOCUMENT_EXTENSIONS:
                raise django_forms.ValidationError('Only PDF, DOC, DOCX, JPG, PNG files are allowed.')
            if f.size > settings.MAX_UPLOAD_SIZE_ASSIGNMENT:
                raise django_forms.ValidationError('File must be under 10 MB.')
        return f


class SubmissionForm(django_forms.ModelForm):
    class Meta:
        model = AssignmentSubmission
        fields = ['submission_file', 'submission_text']
        widgets = {
            'submission_text': django_forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'submission_file': django_forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['submission_file'].required = False
        self.fields['submission_text'].required = False

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('submission_file') and not cleaned.get('submission_text', '').strip():
            raise django_forms.ValidationError('Please provide either a file or text submission.')
        return cleaned

    def clean_submission_file(self):
        f = self.cleaned_data.get('submission_file')
        if f and hasattr(f, 'name'):
            from django.conf import settings
            ext = os.path.splitext(f.name)[1].lower()
            if ext not in settings.ALLOWED_DOCUMENT_EXTENSIONS:
                raise django_forms.ValidationError('Only PDF, DOC, DOCX, JPG, PNG files are allowed.')
            if f.size > settings.MAX_UPLOAD_SIZE_SUBMISSION:
                raise django_forms.ValidationError('File must be under 10 MB.')
        return f


class EvaluationForm(django_forms.ModelForm):
    class Meta:
        model = AssignmentSubmission
        fields = ['marks', 'feedback']
        widgets = {
            'marks':    django_forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'step': '0.5'}),
            'feedback': django_forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'maxlength': 1000}),
        }


# ─────────────────────────────────────────────────────────────────────────────
# Helper
# ─────────────────────────────────────────────────────────────────────────────

def _get_faculty_or_none(request):
    """Return Faculty profile if the user IS a faculty member, else None."""
    if request.user.is_faculty_role:
        return Faculty.objects.filter(user=request.user).first()
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Admin views (admin_required)
# ─────────────────────────────────────────────────────────────────────────────

@admin_required
def assignment_list_admin(request):
    """Admin sees ALL assignments with filter options."""
    assignments = Assignment.objects.select_related('subject__course', 'assigned_by').all()

    search = request.GET.get('search', '').strip()
    course_id = request.GET.get('course', '')
    subject_id = request.GET.get('subject', '')

    if search:
        assignments = assignments.filter(
            Q(title__icontains=search) | Q(assigned_by__full_name__icontains=search)
        )
    if course_id:
        assignments = assignments.filter(subject__course_id=course_id)
    if subject_id:
        assignments = assignments.filter(subject_id=subject_id)

    paginator = Paginator(assignments, 15)
    page = paginator.get_page(request.GET.get('page', 1))

    courses  = Course.objects.filter(is_active=True)
    subjects = Subject.objects.select_related('course').all()

    return render(request, 'admin_panel/assignments/list.html', {
        'assignments': page,
        'courses': courses,
        'subjects': subjects,
        'search': search,
        'selected_course': course_id,
        'selected_subject': subject_id,
        'title': 'Assignment Management',
    })


@admin_required
def assignment_create_admin(request):
    """Admin creates an assignment, choosing subject and faculty from all options."""
    form = AssignmentForm(is_admin=True, data=request.POST or None, files=request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        assignment = form.save(commit=False)
        # Admin must pick the responsible faculty from subject's assigned faculty
        subject = assignment.subject
        if subject.assigned_faculty:
            assignment.assigned_by = subject.assigned_faculty
        else:
            # Fallback: use first active faculty or raise error
            any_faculty = Faculty.objects.filter(user__is_active=True).first()
            if not any_faculty:
                messages.error(request, 'No active faculty exists. Assign faculty to the subject first.')
                return render(request, 'admin_panel/assignments/form.html', {'form': form, 'title': 'Create Assignment'})
            assignment.assigned_by = any_faculty
        assignment.save()
        messages.success(request, f'Assignment "{assignment.title}" created successfully.')
        return redirect('assignments:admin_list')
    return render(request, 'admin_panel/assignments/form.html', {
        'form': form, 'title': 'Create Assignment',
    })


@admin_required
def assignment_submissions_admin(request, pk):
    """Admin views all submissions for an assignment."""
    assignment = get_object_or_404(Assignment.objects.select_related('subject', 'assigned_by'), pk=pk)
    submissions = assignment.submissions.select_related('student').order_by('-submitted_at')
    return render(request, 'admin_panel/assignments/submissions.html', {
        'assignment': assignment, 'submissions': submissions,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Faculty views (faculty_required — also allows admin role)
# ─────────────────────────────────────────────────────────────────────────────

@faculty_required
def assignment_list_faculty(request):
    """Faculty sees only their own assignments. Admin is redirected to admin list."""
    if request.user.is_admin_role:
        return redirect('assignments:admin_list')

    faculty = _get_faculty_or_none(request)
    if not faculty:
        messages.error(request, 'Faculty profile not found.')
        return redirect('dashboard:index')

    assignments = Assignment.objects.filter(
        assigned_by=faculty
    ).select_related('subject').order_by('-created_at')

    paginator = Paginator(assignments, 15)
    page = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'faculty/assignments/list.html', {
        'assignments': page, 'title': 'My Assignments',
    })


@faculty_required
def assignment_create(request):
    """Faculty creates an assignment for their own subjects."""
    if request.user.is_admin_role:
        return redirect('assignments:create_admin')

    faculty = _get_faculty_or_none(request)
    if not faculty:
        messages.error(request, 'Faculty profile not found.')
        return redirect('dashboard:index')

    if not faculty.subjects.exists():
        messages.warning(request, 'You have no assigned subjects. Contact admin to assign subjects first.')
        return redirect('assignments:faculty_list')

    form = AssignmentForm(faculty=faculty, data=request.POST or None, files=request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        assignment = form.save(commit=False)
        # Security: verify the subject actually belongs to this faculty
        subject = form.cleaned_data['subject']
        if subject.assigned_faculty != faculty:
            messages.error(request, 'You are not authorized to create an assignment for that subject.')
            return render(request, 'faculty/assignments/form.html', {'form': form, 'title': 'Create Assignment'})
        assignment.assigned_by = faculty
        assignment.save()
        messages.success(request, f'Assignment "{assignment.title}" created successfully.')
        return redirect('assignments:faculty_list')

    return render(request, 'faculty/assignments/form.html', {
        'form': form, 'title': 'Create Assignment',
    })


@faculty_required
def assignment_submissions(request, pk):
    """Faculty views submissions for their assignment. Admin can view any."""
    assignment = get_object_or_404(Assignment.objects.select_related('subject', 'assigned_by'), pk=pk)

    if request.user.is_faculty_role:
        faculty = _get_faculty_or_none(request)
        if faculty and assignment.assigned_by != faculty:
            messages.error(request, 'You are not authorized to view these submissions.')
            return redirect('assignments:faculty_list')

    submissions = assignment.submissions.select_related('student').order_by('-submitted_at')
    return render(request, 'faculty/assignments/submissions.html', {
        'assignment': assignment, 'submissions': submissions,
    })


@faculty_required
def evaluate_submission(request, pk):
    """Faculty evaluates a submission. Marks validated against max_marks."""
    submission = get_object_or_404(
        AssignmentSubmission.objects.select_related('assignment__subject', 'student'), pk=pk
    )

    if request.user.is_faculty_role:
        faculty = _get_faculty_or_none(request)
        if faculty and submission.assignment.assigned_by != faculty:
            messages.error(request, 'You are not authorized to evaluate this submission.')
            return redirect('assignments:faculty_list')

    form = EvaluationForm(request.POST or None, instance=submission)
    if request.method == 'POST' and form.is_valid():
        evaluation = form.save(commit=False)
        marks = evaluation.marks
        if marks is not None:
            if marks < 0:
                form.add_error('marks', 'Marks cannot be negative.')
            elif marks > submission.assignment.max_marks:
                form.add_error('marks', f'Marks cannot exceed {submission.assignment.max_marks}.')
            else:
                evaluation.status = 'EVALUATED'
                evaluation.save()
                messages.success(request, 'Submission evaluated successfully.')
                return redirect('assignments:submissions', pk=submission.assignment.pk)
        else:
            evaluation.status = 'EVALUATED'
            evaluation.save()
            messages.success(request, 'Feedback saved.')
            return redirect('assignments:submissions', pk=submission.assignment.pk)

    return render(request, 'faculty/assignments/evaluate.html', {
        'form': form, 'submission': submission,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Student views
# ─────────────────────────────────────────────────────────────────────────────

@login_required_custom
def assignment_list_student(request):
    if not request.user.is_student_role:
        return redirect('dashboard:index')

    student = get_object_or_404(Student, user=request.user)
    assignments = Assignment.objects.filter(
        subject__course=student.course,
        subject__semester=student.semester,
    ).select_related('subject', 'assigned_by').order_by('-due_date')

    submissions_map = {
        s.assignment_id: s
        for s in AssignmentSubmission.objects.filter(student=student)
    }

    assignments_data = []
    for a in assignments:
        sub = submissions_map.get(a.pk)
        past_due = a.due_date < timezone.now().date()
        can_submit = (
            not past_due or a.allow_resubmission
        ) and (
            sub is None or a.allow_resubmission
        )
        assignments_data.append({
            'assignment': a,
            'submission': sub,
            'is_past_due': past_due,
            'can_submit': can_submit,
        })

    return render(request, 'student/assignments/list.html', {
        'assignments_data': assignments_data, 'title': 'My Assignments',
    })


@login_required_custom
def submit_assignment(request, pk):
    if not request.user.is_student_role:
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')

    student    = get_object_or_404(Student, user=request.user)
    assignment = get_object_or_404(Assignment, pk=pk)

    # Eligibility: same course + semester
    if assignment.subject.course != student.course or assignment.subject.semester != student.semester:
        messages.error(request, 'You are not eligible for this assignment.')
        return redirect('assignments:student_list')

    today    = timezone.now().date()
    past_due = assignment.due_date < today
    existing = AssignmentSubmission.objects.filter(assignment=assignment, student=student).first()

    # Can this student submit / resubmit?
    if existing:
        if not assignment.allow_resubmission:
            messages.info(request, 'You have already submitted this assignment. Resubmission is not allowed.')
            return redirect('assignments:student_list')
    else:
        if past_due:
            messages.error(request, 'The deadline for this assignment has passed.')
            return redirect('assignments:student_list')

    # Build form — if resubmitting, update the existing record
    form = SubmissionForm(
        request.POST or None,
        files=request.FILES or None,
        instance=existing,
    )
    if request.method == 'POST' and form.is_valid():
        submission = form.save(commit=False)
        submission.assignment = assignment
        submission.student    = student
        if existing:
            submission.status = 'RESUBMITTED'
        else:
            submission.status = 'SUBMITTED'
        submission.save()
        action = 'resubmitted' if existing else 'submitted'
        messages.success(request, f'Assignment {action} successfully.')
        return redirect('assignments:student_list')

    return render(request, 'student/assignments/submit.html', {
        'form': form,
        'assignment': assignment,
        'existing': existing,
        'past_due': past_due,
    })
