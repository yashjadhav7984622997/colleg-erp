from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class Course(models.Model):
    course_code = models.CharField(max_length=20, unique=True)
    course_name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    duration = models.PositiveIntegerField(
        help_text='Duration in years',
        validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    total_semesters = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(20)]
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['course_name']

    def __str__(self):
        return f'{self.course_code} - {self.course_name}'


class Subject(models.Model):
    subject_code = models.CharField(max_length=20, unique=True)
    subject_name = models.CharField(max_length=200)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name='subjects')
    semester = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    assigned_faculty = models.ForeignKey(
        'faculty.Faculty',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='subjects'
    )
    credits = models.PositiveIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['course', 'semester', 'subject_name']
        unique_together = [['course', 'semester', 'subject_code']]

    def __str__(self):
        return f'{self.subject_code} - {self.subject_name}'

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.course_id and self.semester:
            if self.semester > self.course.total_semesters:
                raise ValidationError(
                    f'Semester {self.semester} exceeds course total semesters ({self.course.total_semesters}).'
                )
