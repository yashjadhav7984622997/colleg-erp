import os
from django.db import models
from django.core.validators import RegexValidator
from apps.accounts.models import User


def faculty_image_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'faculty/profiles/{instance.employee_id}{ext}'


phone_validator = RegexValidator(
    regex=r'^(\+91)?[6-9]\d{9}$',
    message='Enter a valid 10-digit Indian mobile number.'
)


class Faculty(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.PROTECT,
        related_name='faculty_profile'
    )
    employee_id = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=15, validators=[phone_validator])
    department = models.CharField(max_length=200)
    designation = models.CharField(max_length=200)
    joining_date = models.DateField()
    qualification = models.CharField(max_length=200)
    profile_image = models.ImageField(
        upload_to=faculty_image_path,
        null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['full_name']
        verbose_name_plural = 'Faculty'

    def __str__(self):
        return f'{self.employee_id} - {self.full_name}'

    def clean(self):
        from django.core.exceptions import ValidationError
        import datetime
        if self.joining_date and self.joining_date > datetime.date.today():
            raise ValidationError({'joining_date': 'Joining date cannot be in the future.'})
