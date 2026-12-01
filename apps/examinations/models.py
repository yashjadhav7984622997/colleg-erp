from django.db import models
from django.core.validators import MinValueValidator
from apps.academics.models import Subject
from apps.students.models import Student
from apps.faculty.models import Faculty


class Examination(models.Model):
    EXAM_TYPE_CHOICES = [
        ('INTERNAL', 'Internal'),
        ('EXTERNAL', 'External'),
        ('PRACTICAL', 'Practical'),
        ('VIVA', 'Viva'),
        ('MID_TERM', 'Mid-Term'),
        ('END_TERM', 'End-Term'),
    ]

    exam_name = models.CharField(max_length=200)
    exam_type = models.CharField(max_length=20, choices=EXAM_TYPE_CHOICES)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name='examinations')
    exam_date = models.DateField()
    maximum_marks = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    academic_year = models.CharField(max_length=20, help_text='e.g. 2024-25')
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-exam_date']

    def __str__(self):
        return f'{self.exam_name} - {self.subject.subject_code} ({self.academic_year})'


class Result(models.Model):
    GRADE_CHOICES = [
        ('O', 'Outstanding (O)'),
        ('A+', 'Excellent (A+)'),
        ('A', 'Very Good (A)'),
        ('B+', 'Good (B+)'),
        ('B', 'Above Average (B)'),
        ('C', 'Average (C)'),
        ('D', 'Pass (D)'),
        ('F', 'Fail (F)'),
        ('AB', 'Absent'),
        ('W', 'Withheld'),
    ]

    examination = models.ForeignKey(Examination, on_delete=models.PROTECT, related_name='results')
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='results')
    obtained_marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    grade = models.CharField(max_length=5, choices=GRADE_CHOICES, blank=True)
    remarks = models.CharField(max_length=255, blank=True)
    entered_by = models.ForeignKey(Faculty, on_delete=models.PROTECT, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [['examination', 'student']]
        ordering = ['examination', 'student']

    def __str__(self):
        return f'{self.student.enrollment_number} - {self.examination.exam_name}'

    @property
    def percentage(self):
        if self.obtained_marks is not None and self.examination.maximum_marks > 0:
            return round((float(self.obtained_marks) / self.examination.maximum_marks) * 100, 2)
        return None

    def calculate_grade(self):
        pct = self.percentage
        if pct is None:
            return ''
        if pct >= 90:
            return 'O'
        elif pct >= 80:
            return 'A+'
        elif pct >= 70:
            return 'A'
        elif pct >= 60:
            return 'B+'
        elif pct >= 55:
            return 'B'
        elif pct >= 50:
            return 'C'
        elif pct >= 40:
            return 'D'
        else:
            return 'F'

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.obtained_marks is not None:
            if self.obtained_marks < 0:
                raise ValidationError({'obtained_marks': 'Marks cannot be negative.'})
            if self.examination_id and self.obtained_marks > self.examination.maximum_marks:
                raise ValidationError({'obtained_marks': 'Marks cannot exceed maximum marks.'})

    def save(self, *args, **kwargs):
        if self.obtained_marks is not None and not self.grade:
            self.grade = self.calculate_grade()
        super().save(*args, **kwargs)
