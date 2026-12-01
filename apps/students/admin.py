from django.contrib import admin
from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['enrollment_number', 'full_name', 'course', 'semester', 'email']
    list_filter = ['course', 'semester', 'gender']
    search_fields = ['enrollment_number', 'full_name', 'email']
