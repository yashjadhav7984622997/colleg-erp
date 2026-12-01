import os
from django.db import models
from django.utils import timezone
from apps.academics.models import Subject
from apps.faculty.models import Faculty
from apps.students.models import Student


def assignment_attachment_path(instance, filename):
    return f'assignments/attachments/{instance.subject.subject_code}/{filename}'


def submission_file_path(instance, filename):
    return f'assignments/submissions/{instance.assignment.id}/{instance.student.enrollment_number}/{filename}'


class Assignment(models.Model):
    title = models.CharField(max_length=300)
    description = models.TextField()
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name='assignments')
    assigned_by = models.ForeignKey(Faculty, on_delete=models.PROTECT, related_name='assignments')
    attachment = models.FileField(upload_to=assignment_attachment_path, null=True, blank=True)
    assigned_date = models.DateField()
    due_date = models.DateField()
    allow_resubmission = models.BooleanField(default=False)
    max_marks = models.PositiveIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-due_date']

    def __str__(self):
        return f'{self.title} - {self.subject.subject_code}'

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.assigned_date and self.due_date:
            if self.due_date < self.assigned_date:
                raise ValidationError({'due_date': 'Due date cannot be before the assigned date.'})

    @property
    def is_past_due(self):
        return self.due_date < timezone.now().date()


class AssignmentSubmission(models.Model):
    STATUS_CHOICES = [
        ('SUBMITTED', 'Submitted'),
        ('EVALUATED', 'Evaluated'),
        ('RESUBMITTED', 'Resubmitted'),
    ]

    assignment = models.ForeignKey(Assignment, on_delete=models.PROTECT, related_name='submissions')
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='submissions')
    submission_file = models.FileField(upload_to=submission_file_path, null=True, blank=True)
    submission_text = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='SUBMITTED')
    marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True, max_length=1000)

    class Meta:
        unique_together = [['assignment', 'student']]
        ordering = ['-submitted_at']

    def __str__(self):
        return f'{self.student.enrollment_number} - {self.assignment.title}'
