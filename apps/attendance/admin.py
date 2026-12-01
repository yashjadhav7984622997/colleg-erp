from django.contrib import admin
from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ['student', 'subject', 'attendance_date', 'status', 'marked_by']
    list_filter = ['status', 'attendance_date', 'subject']
    search_fields = ['student__enrollment_number', 'student__full_name']
