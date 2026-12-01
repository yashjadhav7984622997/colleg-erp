from django.db import models
from apps.students.models import Student
from apps.academics.models import Subject
from apps.faculty.models import Faculty


class Attendance(models.Model):
    STATUS_CHOICES = [
        ('PRESENT', 'Present'),
        ('ABSENT', 'Absent'),
        ('LATE', 'Late'),
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='attendances')
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name='attendances')
    attendance_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    marked_by = models.ForeignKey(Faculty, on_delete=models.PROTECT, related_name='marked_attendances')
    remarks = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [['student', 'subject', 'attendance_date']]
        ordering = ['-attendance_date', 'student']

    def __str__(self):
        return f'{self.student.enrollment_number} | {self.subject.subject_code} | {self.attendance_date} | {self.status}'
