"""
Tests: Attendance — admin mark, faculty mark, student view, duplicate prevention.
"""
import datetime
from django.test import TestCase, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.academics.models import Course, Subject
from apps.students.models import Student
from apps.faculty.models import Faculty
from apps.attendance.models import Attendance


def _setup_world():
    course, _ = Course.objects.get_or_create(
        course_code='ATTEST',
        defaults={'course_name': 'Att Course', 'duration': 2, 'total_semesters': 4, 'is_active': True}
    )
    fu, _ = User.objects.get_or_create(
        username='fac_att',
        defaults={'email': 'fac_att@t.com', 'role': User.Role.FACULTY}
    )
    fu.set_password('Fac@1234'); fu.save()
    fac, _ = Faculty.objects.get_or_create(
        employee_id='FAT001',
        defaults={
            'user': fu, 'full_name': 'Att Fac', 'email': 'fac_att@t.com',
            'phone_number': '9876540010', 'department': 'CS',
            'designation': 'Lecturer', 'joining_date': datetime.date(2020, 1, 1),
            'qualification': 'MTech',
        }
    )
    subject, _ = Subject.objects.get_or_create(
        subject_code='ATTSUB',
        defaults={
            'subject_name': 'Att Subject', 'course': course,
            'semester': 1, 'assigned_faculty': fac, 'credits': 3,
        }
    )
    su, _ = User.objects.get_or_create(
        username='stu_att',
        defaults={'email': 'stu_att@t.com', 'role': User.Role.STUDENT}
    )
    su.set_password('Stu@1234'); su.save()
    student, _ = Student.objects.get_or_create(
        enrollment_number='ENATT001',
        defaults={
            'user': su, 'full_name': 'Att Student',
            'date_of_birth': datetime.date(2000, 1, 1),
            'gender': 'M', 'email': 'stu_att@t.com', 'phone_number': '9876540011',
            'address': 'Addr', 'course': course, 'semester': 1,
            'admission_date': datetime.date(2023, 7, 1),
        }
    )
    au, _ = User.objects.get_or_create(
        username='adm_att',
        defaults={'email': 'adm_att@t.com', 'role': User.Role.ADMIN, 'is_staff': True}
    )
    au.set_password('Admin@123'); au.save()
    return au, fu, fac, su, student, subject, course


class AttendanceMarkTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin, self.fu, self.fac, self.su, self.student, self.subject, self.course = _setup_world()

    def _post_attendance(self, subject, date, status='PRESENT', user=None):
        if user:
            self.client.force_login(user)
        return self.client.post(
            f"{reverse('attendance:mark')}?subject={subject.pk}&attendance_date={date}",
            {
                'subject': subject.pk,
                'attendance_date': date,
                'save_attendance': '1',
                f'status_{self.student.pk}': status,
            },
            follow=True,
        )

    def test_faculty_can_mark_attendance(self):
        today = datetime.date.today().isoformat()
        r = self._post_attendance(self.subject, today, user=self.fu)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(
            Attendance.objects.filter(
                student=self.student, subject=self.subject,
                attendance_date=today,
            ).exists()
        )

    def test_admin_can_mark_attendance_without_faculty_profile(self):
        today = datetime.date.today().isoformat()
        r = self._post_attendance(self.subject, today, user=self.admin)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(
            Attendance.objects.filter(
                student=self.student, subject=self.subject,
                attendance_date=today,
            ).exists()
        )

    def test_duplicate_attendance_uses_update(self):
        today = datetime.date.today().isoformat()
        self._post_attendance(self.subject, today, 'PRESENT', user=self.fu)
        self._post_attendance(self.subject, today, 'ABSENT', user=self.fu)
        # Should be only one record, updated to ABSENT
        records = Attendance.objects.filter(
            student=self.student, subject=self.subject, attendance_date=today
        )
        self.assertEqual(records.count(), 1)
        self.assertEqual(records.first().status, 'ABSENT')

    def test_student_cannot_mark_attendance(self):
        self.client.force_login(self.su)
        r = self.client.get(reverse('attendance:mark'))
        # Should redirect away (not a faculty or admin)
        self.assertNotEqual(r.status_code, 200)

    def test_student_views_own_attendance(self):
        # Create attendance record
        Attendance.objects.create(
            student=self.student, subject=self.subject,
            attendance_date=datetime.date.today(),
            status='PRESENT', marked_by=self.fac,
        )
        self.client.force_login(self.su)
        r = self.client.get(reverse('attendance:student_attendance'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'PRESENT')

    def test_attendance_percentage_calculation(self):
        # 3 present, 1 absent out of 4 = 75%
        for i in range(3):
            Attendance.objects.create(
                student=self.student, subject=self.subject,
                attendance_date=datetime.date.today() - datetime.timedelta(days=i),
                status='PRESENT', marked_by=self.fac,
            )
        Attendance.objects.create(
            student=self.student, subject=self.subject,
            attendance_date=datetime.date.today() - datetime.timedelta(days=3),
            status='ABSENT', marked_by=self.fac,
        )
        self.client.force_login(self.su)
        r = self.client.get(reverse('attendance:student_attendance'))
        self.assertContains(r, '75.0')

    def test_late_counts_as_present_in_percentage(self):
        Attendance.objects.create(
            student=self.student, subject=self.subject,
            attendance_date=datetime.date.today(),
            status='LATE', marked_by=self.fac,
        )
        self.client.force_login(self.su)
        r = self.client.get(reverse('attendance:student_attendance'))
        # 1 late / 1 total = 100%
        self.assertContains(r, '100.0')


class AttendanceAdminListTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin, self.fu, self.fac, self.su, self.student, self.subject, _ = _setup_world()

    def test_admin_can_view_attendance_list(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse('attendance:admin_list'))
        self.assertEqual(r.status_code, 200)

    def test_student_cannot_view_attendance_list(self):
        self.client.force_login(self.su)
        r = self.client.get(reverse('attendance:admin_list'), follow=True)
        # Should be redirected
        self.assertNotIn(b'Attendance Records', r.content)
