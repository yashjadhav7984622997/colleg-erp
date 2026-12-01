import os
from django.db import models
from django.core.validators import RegexValidator
from apps.accounts.models import User
from apps.academics.models import Course


def student_image_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'students/profiles/{instance.enrollment_number}{ext}'


phone_validator = RegexValidator(
    regex=r'^(\+91)?[6-9]\d{9}$',
    message='Enter a valid 10-digit Indian mobile number.'
)


class Student(models.Model):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]

    user = models.OneToOneField(
        User, on_delete=models.PROTECT,
        related_name='student_profile'
    )
    enrollment_number = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=200)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=15, validators=[phone_validator])
    address = models.TextField()
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name='students')
    semester = models.PositiveIntegerField()
    admission_date = models.DateField()
    profile_image = models.ImageField(
        upload_to=student_image_path,
        null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['full_name']

    def __str__(self):
        return f'{self.enrollment_number} - {self.full_name}'

    def clean(self):
        from django.core.exceptions import ValidationError
        import datetime
        if self.date_of_birth and self.date_of_birth >= datetime.date.today():
            raise ValidationError({'date_of_birth': 'Date of birth must be in the past.'})
        if self.admission_date and self.admission_date > datetime.date.today():
            raise ValidationError({'admission_date': 'Admission date cannot be in the future.'})
        if self.course_id and self.semester:
            if self.semester > self.course.total_semesters:
                raise ValidationError({'semester': f'Semester exceeds course maximum ({self.course.total_semesters}).'})
