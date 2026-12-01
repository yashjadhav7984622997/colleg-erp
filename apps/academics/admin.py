from django.contrib import admin
from .models import Course, Subject


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['course_code', 'course_name', 'duration', 'total_semesters', 'is_active']
    list_filter = ['is_active']
    search_fields = ['course_code', 'course_name']


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ['subject_code', 'subject_name', 'course', 'semester', 'assigned_faculty', 'credits']
    list_filter = ['course', 'semester']
    search_fields = ['subject_code', 'subject_name']
