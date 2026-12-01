from django import forms
from .models import Course, Subject
from apps.faculty.models import Faculty


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ['course_code', 'course_name', 'description', 'duration', 'total_semesters', 'is_active']
        widgets = {
            'course_code': forms.TextInput(attrs={'class': 'form-control'}),
            'course_name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'duration': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'total_semesters': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean_course_code(self):
        code = self.cleaned_data['course_code'].strip().upper()
        qs = Course.objects.filter(course_code=code)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('This course code already exists.')
        return code


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ['subject_code', 'subject_name', 'course', 'semester', 'assigned_faculty', 'credits']
        widgets = {
            'subject_code': forms.TextInput(attrs={'class': 'form-control'}),
            'subject_name': forms.TextInput(attrs={'class': 'form-control'}),
            'course': forms.Select(attrs={'class': 'form-select'}),
            'semester': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'assigned_faculty': forms.Select(attrs={'class': 'form-select'}),
            'credits': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_faculty'].queryset = Faculty.objects.filter(user__is_active=True)
        self.fields['assigned_faculty'].required = False
        self.fields['course'].queryset = Course.objects.filter(is_active=True)

    def clean(self):
        cleaned = super().clean()
        course = cleaned.get('course')
        semester = cleaned.get('semester')
        subject_code = cleaned.get('subject_code', '').strip().upper()
        
        if course and semester and semester > course.total_semesters:
            self.add_error('semester', f'Semester exceeds course maximum ({course.total_semesters}).')
        
        if subject_code:
            qs = Subject.objects.filter(subject_code=subject_code)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error('subject_code', 'This subject code already exists.')
        
        return cleaned

    def clean_subject_code(self):
        return self.cleaned_data['subject_code'].strip().upper()
