from django.contrib import admin
from .models import Examination, Result


@admin.register(Examination)
class ExaminationAdmin(admin.ModelAdmin):
    list_display = ['exam_name', 'exam_type', 'subject', 'exam_date', 'maximum_marks', 'is_published']
    list_filter = ['exam_type', 'is_published']


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ['student', 'examination', 'obtained_marks', 'grade']
    list_filter = ['grade']
