from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django import forms as django_forms
from apps.accounts.decorators import admin_required, login_required_custom
from .models import Faculty
from .forms import FacultyCreateForm, FacultyUpdateForm


# ─────────────────────────────────────────────────────────────────────────────
# Admin CRUD
# ─────────────────────────────────────────────────────────────────────────────

@admin_required
def faculty_list(request):
    faculty = Faculty.objects.select_related('user').all()

    search = request.GET.get('search', '').strip()
    if search:
        faculty = faculty.filter(
            Q(full_name__icontains=search) |
            Q(employee_id__icontains=search) |
            Q(email__icontains=search)
        )

    department = request.GET.get('department', '')
    if department:
        faculty = faculty.filter(department__icontains=department)

    paginator    = Paginator(faculty, 15)
    faculty_page = paginator.get_page(request.GET.get('page', 1))
    departments  = Faculty.objects.values_list('department', flat=True).distinct().order_by('department')

    return render(request, 'admin_panel/faculty/list.html', {
        'faculty_list':        faculty_page,
        'departments':         departments,
        'search':              search,
        'selected_department': department,
        'title':               'Faculty Management',
    })


@admin_required
def faculty_create(request):
    if request.method == 'POST':
        form = FacultyCreateForm(request.POST, request.FILES)
        if form.is_valid():
            faculty = form.save()
            messages.success(request, f'Faculty {faculty.full_name} created successfully.')
            return redirect('faculty:detail', pk=faculty.pk)
    else:
        form = FacultyCreateForm()

    return render(request, 'admin_panel/faculty/form.html', {
        'form': form, 'title': 'Add Faculty', 'action': 'Create',
    })


@admin_required
def faculty_detail(request, pk):
    faculty  = get_object_or_404(Faculty.objects.select_related('user'), pk=pk)
    subjects = faculty.subjects.select_related('course').all()
    return render(request, 'admin_panel/faculty/detail.html', {
        'faculty': faculty, 'subjects': subjects, 'title': f'Faculty: {faculty.full_name}',
    })


@admin_required
def faculty_edit(request, pk):
    faculty = get_object_or_404(Faculty, pk=pk)
    if request.method == 'POST':
        form = FacultyUpdateForm(request.POST, request.FILES, instance=faculty)
        if form.is_valid():
            form.save()
            messages.success(request, 'Faculty updated successfully.')
            return redirect('faculty:detail', pk=pk)
    else:
        form = FacultyUpdateForm(instance=faculty)

    return render(request, 'admin_panel/faculty/form.html', {
        'form': form, 'title': 'Edit Faculty', 'action': 'Update', 'faculty': faculty,
    })


@admin_required
def faculty_deactivate(request, pk):
    faculty = get_object_or_404(Faculty, pk=pk)
    if request.method == 'POST':
        faculty.user.is_active = False
        faculty.user.save()
        messages.success(request, f'{faculty.full_name} has been deactivated.')
        return redirect('faculty:list')
    return render(request, 'admin_panel/faculty/confirm_deactivate.html', {'faculty': faculty})


@admin_required
def faculty_activate(request, pk):
    faculty = get_object_or_404(Faculty, pk=pk)
    if request.method == 'POST':
        faculty.user.is_active = True
        faculty.user.save()
        messages.success(request, f'{faculty.full_name} has been activated.')
        return redirect('faculty:list')
    return render(request, 'admin_panel/faculty/confirm_activate.html', {'faculty': faculty})


# ─────────────────────────────────────────────────────────────────────────────
# Faculty self-service
# ─────────────────────────────────────────────────────────────────────────────

class FacultySelfUpdateForm(django_forms.ModelForm):
    class Meta:
        model  = Faculty
        fields = ['phone_number', 'qualification', 'profile_image']
        widgets = {
            'phone_number':  django_forms.TextInput(attrs={'class': 'form-control'}),
            'qualification': django_forms.TextInput(attrs={'class': 'form-control'}),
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
def faculty_profile(request):
    if not request.user.is_faculty_role:
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')
    faculty  = get_object_or_404(Faculty, user=request.user)
    subjects = faculty.subjects.select_related('course').all()
    return render(request, 'faculty/profile.html', {'faculty': faculty, 'subjects': subjects})


@login_required_custom
def faculty_profile_edit(request):
    if not request.user.is_faculty_role:
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')

    faculty = get_object_or_404(Faculty, user=request.user)
    form = FacultySelfUpdateForm(
        request.POST or None,
        request.FILES or None,
        instance=faculty,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Profile updated successfully.')
        return redirect('faculty:profile')

    return render(request, 'faculty/profile_edit.html', {
        'form': form, 'faculty': faculty, 'title': 'Edit Profile',
    })
