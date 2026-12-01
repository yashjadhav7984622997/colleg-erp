from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from apps.accounts.decorators import admin_required
from .models import Course, Subject
from .forms import CourseForm, SubjectForm


# ——— Course views ———

@admin_required
def course_list(request):
    courses = Course.objects.all()
    search = request.GET.get('search', '').strip()
    if search:
        courses = courses.filter(
            Q(course_code__icontains=search) | Q(course_name__icontains=search)
        )
    paginator = Paginator(courses, 15)
    page = paginator.get_page(request.GET.get('page', 1))
    return render(request, 'admin_panel/academics/course_list.html', {
        'courses': page, 'search': search, 'title': 'Courses'
    })


@admin_required
def course_create(request):
    form = CourseForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Course created successfully.')
        return redirect('academics:course_list')
    return render(request, 'admin_panel/academics/course_form.html', {
        'form': form, 'title': 'Add Course', 'action': 'Create'
    })


@admin_required
def course_edit(request, pk):
    course = get_object_or_404(Course, pk=pk)
    form = CourseForm(request.POST or None, instance=course)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Course updated successfully.')
        return redirect('academics:course_list')
    return render(request, 'admin_panel/academics/course_form.html', {
        'form': form, 'title': 'Edit Course', 'action': 'Update', 'course': course
    })


@admin_required
def course_detail(request, pk):
    course = get_object_or_404(Course, pk=pk)
    subjects = course.subjects.select_related('assigned_faculty').all()
    students = course.students.select_related('user').all()
    return render(request, 'admin_panel/academics/course_detail.html', {
        'course': course, 'subjects': subjects, 'students': students
    })


# ——— Subject views ———

@admin_required
def subject_list(request):
    subjects = Subject.objects.select_related('course', 'assigned_faculty').all()
    search = request.GET.get('search', '').strip()
    course_id = request.GET.get('course', '')
    if search:
        subjects = subjects.filter(
            Q(subject_code__icontains=search) | Q(subject_name__icontains=search)
        )
    if course_id:
        subjects = subjects.filter(course_id=course_id)
    
    paginator = Paginator(subjects, 15)
    page = paginator.get_page(request.GET.get('page', 1))
    courses = Course.objects.filter(is_active=True)
    return render(request, 'admin_panel/academics/subject_list.html', {
        'subjects': page, 'courses': courses,
        'search': search, 'selected_course': course_id, 'title': 'Subjects'
    })


@admin_required
def subject_create(request):
    form = SubjectForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Subject created successfully.')
        return redirect('academics:subject_list')
    return render(request, 'admin_panel/academics/subject_form.html', {
        'form': form, 'title': 'Add Subject', 'action': 'Create'
    })


@admin_required
def subject_edit(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    form = SubjectForm(request.POST or None, instance=subject)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Subject updated successfully.')
        return redirect('academics:subject_list')
    return render(request, 'admin_panel/academics/subject_form.html', {
        'form': form, 'title': 'Edit Subject', 'action': 'Update', 'subject': subject
    })
