from django import forms
from django.db import transaction
from apps.accounts.models import User
from .models import Faculty


class FacultyCreateForm(forms.ModelForm):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        min_length=8,
    )

    class Meta:
        model = Faculty
        fields = [
            'employee_id', 'full_name', 'email', 'phone_number',
            'department', 'designation', 'joining_date', 'qualification', 'profile_image'
        ]
        widgets = {
            'employee_id': forms.TextInput(attrs={'class': 'form-control'}),
            'full_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'designation': forms.TextInput(attrs={'class': 'form-control'}),
            'joining_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'qualification': forms.TextInput(attrs={'class': 'form-control'}),
            'profile_image': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('This username is already taken.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if Faculty.objects.filter(email=email).exists():
            raise forms.ValidationError('A faculty member with this email already exists.')
        return email

    def clean_employee_id(self):
        eid = self.cleaned_data['employee_id'].strip().upper()
        if Faculty.objects.filter(employee_id=eid).exists():
            raise forms.ValidationError('This employee ID is already in use.')
        return eid

    def clean_profile_image(self):
        image = self.cleaned_data.get('profile_image')
        if image:
            import os
            from django.conf import settings
            ext = os.path.splitext(image.name)[1].lower()
            if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
                raise forms.ValidationError('Only JPG, JPEG, PNG images are allowed.')
            if image.size > settings.MAX_UPLOAD_SIZE_PROFILE:
                raise forms.ValidationError('Profile image must be under 2 MB.')
        return image

    @transaction.atomic
    def save(self, commit=True):
        user = User.objects.create_user(
            username=self.cleaned_data['username'],
            password=self.cleaned_data['password'],
            email=self.cleaned_data['email'],
            first_name=self.cleaned_data['full_name'].split()[0],
            last_name=' '.join(self.cleaned_data['full_name'].split()[1:]),
            role=User.Role.FACULTY,
        )
        faculty = super().save(commit=False)
        faculty.user = user
        if commit:
            faculty.save()
        return faculty


class FacultyUpdateForm(forms.ModelForm):
    class Meta:
        model = Faculty
        fields = [
            'full_name', 'email', 'phone_number', 'department',
            'designation', 'joining_date', 'qualification', 'profile_image'
        ]
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'designation': forms.TextInput(attrs={'class': 'form-control'}),
            'joining_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'qualification': forms.TextInput(attrs={'class': 'form-control'}),
            'profile_image': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        qs = Faculty.objects.filter(email=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('A faculty member with this email already exists.')
        return email
