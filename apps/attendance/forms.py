from django import forms
from django.utils import timezone
from apps.academics.models import Subject, Course


class AttendanceFilterForm(forms.Form):
    """
    For Faculty: subject queryset limited to assigned subjects.
    For Admin: all subjects shown; course/semester dropdowns appear.
    """
    subject = forms.ModelChoiceField(
        queryset=Subject.objects.none(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label='-- Select Subject --',
    )
    attendance_date = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        initial=timezone.now,
    )

    def __init__(self, faculty=None, is_admin=False, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if faculty:
            self.fields['subject'].queryset = (
                faculty.subjects.select_related('course').all()
            )
        elif is_admin:
            self.fields['subject'].queryset = (
                Subject.objects.select_related('course').all().order_by('course__course_name', 'semester')
            )
        else:
            self.fields['subject'].queryset = Subject.objects.none()
