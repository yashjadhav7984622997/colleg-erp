"""
Tests: Cross-role permission enforcement — IDOR, privilege escalation, URL-level checks.
"""
import datetime
from django.test import TestCase, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.academics.models import Course, Subject
from apps.students.models import Student
from apps.faculty.models import Faculty
from apps.fees.models import Fee
from decimal import Decimal


def _make_user(username, role, password='Pass@1234'):
    u, _ = User.objects.get_or_create(
        username=username,
        defaults={'email': f'{username}@t.com', 'role': role}
    )
    u.set_password(password); u.save()
    return u


def _make_student_obj(user, course):
    s, _ = Student.objects.get_or_create(
        enrollment_number=f'PERM_{user.username}',
        defaults={
            'user': user, 'full_name': 'Perm Student',
            'date_of_birth': datetime.date(2000, 1, 1),
            'gender': 'M', 'email': user.email, 'phone_number': '9876540050',
            'address': 'Addr', 'course': course, 'semester': 1,
            'admission_date': datetime.date(2023, 7, 1),
        }
    )
    return s


def _make_faculty_obj(user):
    f, _ = Faculty.objects.get_or_create(
        employee_id=f'PERM_{user.username}',
        defaults={
            'user': user, 'full_name': 'Perm Fac', 'email': user.email,
            'phone_number': '9876540051', 'department': 'CS',
            'designation': 'Lecturer', 'joining_date': datetime.date(2020, 1, 1),
            'qualification': 'MTech',
        }
    )
    return f


class IDORTests(TestCase):
    """Students should not be able to view another student's data by changing URL IDs."""
    def setUp(self):
        self.client = Client()
        self.course, _ = Course.objects.get_or_create(
            course_code='PTEST',
            defaults={'course_name': 'Perm Course', 'duration': 2, 'total_semesters': 4, 'is_active': True}
        )
        su1 = _make_user('stu_p1', User.Role.STUDENT)
        su2 = _make_user('stu_p2', User.Role.STUDENT)
        self.student1 = _make_student_obj(su1, self.course)
        self.student2 = _make_student_obj(su2, self.course)
        self.fee2 = Fee.objects.create(
            student=self.student2, academic_year='2024-25',
            total_fee=Decimal('50000'), due_date=datetime.date(2025, 6, 30),
        )
        self.su1 = su1

    def test_student_cannot_view_another_students_fee_detail(self):
        self.client.force_login(self.su1)
        # student1 tries to access student2's fee record by ID
        r = self.client.get(reverse('fees:detail', args=[self.fee2.pk]), follow=True)
        # admin_required should redirect non-admin
        content = r.content.decode()
        # Must NOT show student2's fee data
        self.assertNotIn('50000', content) or self.assertIn('permission', content.lower())

    def test_student_cannot_access_admin_student_detail(self):
        self.client.force_login(self.su1)
        r = self.client.get(reverse('students:detail', args=[self.student2.pk]), follow=True)
        # Should redirect because admin_required
        self.assertNotIn(b'Student: Perm Student', r.content)


class PrivilegeEscalationTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.fu = _make_user('fac_priv', User.Role.FACULTY)
        self.fac = _make_faculty_obj(self.fu)
        self.au = _make_user('adm_priv', User.Role.ADMIN)
        self.su = _make_user('stu_priv', User.Role.STUDENT)
        self.course, _ = Course.objects.get_or_create(
            course_code='ESCTEST',
            defaults={'course_name': 'Esc Course', 'duration': 2, 'total_semesters': 4, 'is_active': True}
        )
        self.student = _make_student_obj(self.su, self.course)

    def test_faculty_cannot_access_student_create(self):
        self.client.force_login(self.fu)
        r = self.client.get(reverse('students:create'), follow=True)
        self.assertNotIn(b'Add Student', r.content)

    def test_student_cannot_access_fee_create(self):
        self.client.force_login(self.su)
        r = self.client.get(reverse('fees:create'), follow=True)
        self.assertNotIn(b'Create Fee Record', r.content)

    def test_anonymous_user_redirected_to_login(self):
        protected_urls = [
            reverse('dashboard:admin'),
            reverse('students:list'),
            reverse('faculty:list'),
            reverse('fees:list'),
            reverse('examinations:list'),
        ]
        for url in protected_urls:
            r = self.client.get(url, follow=True)
            self.assertIn('/accounts/login/', r.redirect_chain[0][0],
                          msg=f"URL {url} did not redirect to login")

    def test_student_cannot_post_to_deactivate_another_student(self):
        self.client.force_login(self.su)
        r = self.client.post(
            reverse('students:deactivate', args=[self.student.pk]), follow=True
        )
        # Should be redirected, student stays active
        self.student.user.refresh_from_db()
        self.assertTrue(self.student.user.is_active)
