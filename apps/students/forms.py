import os
from django import forms
from django.db import transaction
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from apps.accounts.models import User
from apps.academics.models import Course
from .models import Student


class StudentCreateForm(forms.ModelForm):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. john_doe'}),
        help_text='Login username for the student.',
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Min. 8 characters'}),
        min_length=8,
    )
    password2 = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Re-enter password'}),
    )

    class Meta:
        model = Student
        fields = [
            'enrollment_number', 'full_name', 'date_of_birth', 'gender',
            'email', 'phone_number', 'address', 'course', 'semester',
            'admission_date', 'profile_image',
        ]
        widgets = {
            'enrollment_number': forms.TextInput(attrs={'class': 'form-control'}),
            'full_name':         forms.TextInput(attrs={'class': 'form-control'}),
            'date_of_birth':     forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'gender':            forms.Select(attrs={'class': 'form-select'}),
            'email':             forms.EmailInput(attrs={'class': 'form-control'}),
            'phone_number':      forms.TextInput(attrs={'class': 'form-control', 'placeholder': '9XXXXXXXXX'}),
            'address':           forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'course':            forms.Select(attrs={'class': 'form-select'}),
            'semester':          forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'admission_date':    forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'profile_image':     forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['course'].queryset = Course.objects.filter(is_active=True)
        self.fields['profile_image'].required = False

    # ── field-level validators ──────────────────────────────────────────────

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if not username:
            raise forms.ValidationError('Username is required.')
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('This username is already taken.')
        return username

    def clean_password(self):
        password = self.cleaned_data.get('password', '')
        try:
            validate_password(password)
        except ValidationError as e:
            raise forms.ValidationError(list(e.messages))
        return password

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if Student.objects.filter(email=email).exists():
            raise forms.ValidationError('A student with this email already exists.')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('This email is already registered.')
        return email

    def clean_enrollment_number(self):
        en = self.cleaned_data['enrollment_number'].strip().upper()
        if not en:
            raise forms.ValidationError('Enrollment number is required.')
        if Student.objects.filter(enrollment_number=en).exists():
            raise forms.ValidationError('This enrollment number is already in use.')
        return en

    def clean_full_name(self):
        name = self.cleaned_data.get('full_name', '').strip()
        if not name:
            raise forms.ValidationError('Full name is required.')
        return name

    def clean_profile_image(self):
        image = self.cleaned_data.get('profile_image')
        if image and hasattr(image, 'name'):
            from django.conf import settings
            ext = os.path.splitext(image.name)[1].lower()
            if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
                raise forms.ValidationError('Only JPG, JPEG, PNG images are allowed.')
            if image.size > settings.MAX_UPLOAD_SIZE_PROFILE:
                raise forms.ValidationError('Profile image must be under 2 MB.')
        return image

    # ── cross-field validation ──────────────────────────────────────────────

    def clean(self):
        cleaned = super().clean()
        password  = cleaned.get('password')
        password2 = cleaned.get('password2')
        if password and password2 and password != password2:
            self.add_error('password2', 'Passwords do not match.')

        course   = cleaned.get('course')
        semester = cleaned.get('semester')
        if course and semester:
            if semester < 1 or semester > course.total_semesters:
                self.add_error('semester',
                    f'Semester must be between 1 and {course.total_semesters} for {course.course_name}.')

        import datetime
        dob = cleaned.get('date_of_birth')
        if dob and dob >= datetime.date.today():
            self.add_error('date_of_birth', 'Date of birth must be in the past.')

        adm = cleaned.get('admission_date')
        if adm and adm > datetime.date.today():
            self.add_error('admission_date', 'Admission date cannot be in the future.')

        return cleaned

    # ── atomic save ────────────────────────────────────────────────────────

    @transaction.atomic
    def save(self, commit=True):
        full_name = self.cleaned_data['full_name']
        parts = full_name.split()
        user = User.objects.create_user(
            username=self.cleaned_data['username'],
            password=self.cleaned_data['password'],
            email=self.cleaned_data['email'],
            first_name=parts[0],
            last_name=' '.join(parts[1:]) if len(parts) > 1 else '',
            role=User.Role.STUDENT,
        )
        student = super().save(commit=False)
        student.user = user
        if commit:
            student.full_clean()
            student.save()
        return student


class StudentUpdateForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = [
            'full_name', 'date_of_birth', 'gender', 'email',
            'phone_number', 'address', 'course', 'semester',
            'admission_date', 'profile_image',
        ]
        widgets = {
            'full_name':      forms.TextInput(attrs={'class': 'form-control'}),
            'date_of_birth':  forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'gender':         forms.Select(attrs={'class': 'form-select'}),
            'email':          forms.EmailInput(attrs={'class': 'form-control'}),
            'phone_number':   forms.TextInput(attrs={'class': 'form-control'}),
            'address':        forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'course':         forms.Select(attrs={'class': 'form-select'}),
            'semester':       forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'admission_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'profile_image':  forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['course'].queryset = Course.objects.filter(is_active=True)
        self.fields['profile_image'].required = False

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        qs = Student.objects.filter(email=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('A student with this email already exists.')
        return email

    def clean(self):
        cleaned = super().clean()
        course   = cleaned.get('course')
        semester = cleaned.get('semester')
        if course and semester:
            if semester < 1 or semester > course.total_semesters:
                self.add_error('semester',
                    f'Semester must be between 1 and {course.total_semesters} for {course.course_name}.')
        import datetime
        dob = cleaned.get('date_of_birth')
        if dob and dob >= datetime.date.today():
            self.add_error('date_of_birth', 'Date of birth must be in the past.')
        return cleaned

    def clean_profile_image(self):
        image = self.cleaned_data.get('profile_image')
        if image and hasattr(image, 'name'):
            import os
            from django.conf import settings
            ext = os.path.splitext(image.name)[1].lower()
            if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
                raise forms.ValidationError('Only JPG, JPEG, PNG images are allowed.')
            if image.size > settings.MAX_UPLOAD_SIZE_PROFILE:
                raise forms.ValidationError('Profile image must be under 2 MB.')
        return image
