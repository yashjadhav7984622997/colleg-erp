from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django import forms as django_forms
from apps.accounts.decorators import admin_required, login_required_custom
from .models import Student
from .forms import StudentCreateForm, StudentUpdateForm
from apps.academics.models import Course


# ─────────────────────────────────────────────────────────────────────────────
# Admin CRUD
# ─────────────────────────────────────────────────────────────────────────────

@admin_required
def student_list(request):
    students = Student.objects.select_related('course', 'user').all()

    search = request.GET.get('search', '').strip()
    if search:
        students = students.filter(
            Q(full_name__icontains=search) |
            Q(enrollment_number__icontains=search) |
            Q(email__icontains=search)
        )

    course_id = request.GET.get('course', '')
    semester  = request.GET.get('semester', '')
    if course_id:
        students = students.filter(course_id=course_id)
    if semester:
        students = students.filter(semester=semester)

    paginator    = Paginator(students, 15)
    students_page = paginator.get_page(request.GET.get('page', 1))
    courses      = Course.objects.filter(is_active=True)

    return render(request, 'admin_panel/students/list.html', {
        'students':          students_page,
        'courses':           courses,
        'search':            search,
        'selected_course':   course_id,
        'selected_semester': semester,
        'title':             'Student Management',
    })


@admin_required
def student_create(request):
    if request.method == 'POST':
        form = StudentCreateForm(request.POST, request.FILES)
        if form.is_valid():
            student = form.save()
            messages.success(request, f'Student {student.full_name} created successfully.')
            return redirect('students:detail', pk=student.pk)
    else:
        form = StudentCreateForm()

    return render(request, 'admin_panel/students/form.html', {
        'form': form, 'title': 'Add Student', 'action': 'Create',
    })


@admin_required
def student_detail(request, pk):
    student = get_object_or_404(Student.objects.select_related('course', 'user'), pk=pk)
    return render(request, 'admin_panel/students/detail.html', {
        'student': student, 'title': f'Student: {student.full_name}',
    })


@admin_required
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        form = StudentUpdateForm(request.POST, request.FILES, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, 'Student updated successfully.')
            return redirect('students:detail', pk=pk)
    else:
        form = StudentUpdateForm(instance=student)

    return render(request, 'admin_panel/students/form.html', {
        'form': form, 'title': 'Edit Student', 'action': 'Update', 'student': student,
    })


@admin_required
def student_deactivate(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        student.user.is_active = False
        student.user.save()
        messages.success(request, f'{student.full_name} has been deactivated.')
        return redirect('students:list')
    return render(request, 'admin_panel/students/confirm_deactivate.html', {'student': student})


@admin_required
def student_activate(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        student.user.is_active = True
        student.user.save()
        messages.success(request, f'{student.full_name} has been activated.')
        return redirect('students:list')
    return render(request, 'admin_panel/students/confirm_activate.html', {'student': student})


# ─────────────────────────────────────────────────────────────────────────────
# Student self-service
# ─────────────────────────────────────────────────────────────────────────────

class StudentSelfUpdateForm(django_forms.ModelForm):
    """Fields a student is allowed to update themselves."""
    class Meta:
        model  = Student
        fields = ['phone_number', 'address', 'profile_image']
        widgets = {
            'phone_number':  django_forms.TextInput(attrs={'class': 'form-control'}),
            'address':       django_forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'profile_image': django_forms.FileInput(attrs={'class': 'form-control'}),
        }

    def clean_profile_image(self):
        image = self.cleaned_data.get('profile_image')
        if image and hasattr(image, 'name'):
            import os
            from django.conf import settings
            ext = os.path.splitext(image.name)[1].lower()
            if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
                raise django_forms.ValidationError('Only JPG, JPEG, PNG images are allowed.')
            if image.size > settings.MAX_UPLOAD_SIZE_PROFILE:
                raise django_forms.ValidationError('Profile image must be under 2 MB.')
        return image


@login_required_custom
def student_profile(request):
    """Student views their own profile."""
    if not request.user.is_student_role:
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')
    student = get_object_or_404(Student, user=request.user)
    return render(request, 'student/profile.html', {'student': student})


@login_required_custom
def student_profile_edit(request):
    """Student edits their own permitted fields."""
    if not request.user.is_student_role:
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')

    student = get_object_or_404(Student, user=request.user)
    form = StudentSelfUpdateForm(
        request.POST or None,
        request.FILES or None,
        instance=student,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Profile updated successfully.')
        return redirect('students:profile')

    return render(request, 'student/profile_edit.html', {
        'form': form, 'student': student, 'title': 'Edit Profile',
    })
