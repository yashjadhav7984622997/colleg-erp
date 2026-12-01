"""
Tests: Student CRUD — create, edit, activate/deactivate, duplicate, validation.
"""
import datetime
from django.test import TestCase, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.academics.models import Course
from apps.students.models import Student


def make_course(code='MCA', sems=6):
    c, _ = Course.objects.get_or_create(
        course_code=code,
        defaults={
            'course_name': f'Course {code}',
            'duration': 3,
            'total_semesters': sems,
            'is_active': True,
        }
    )
    return c


def make_admin():
    u, _ = User.objects.get_or_create(
        username='adm_st',
        defaults={
            'email': 'adm_st@test.com',
            'role': User.Role.ADMIN,
            'is_staff': True,
        }
    )
    u.set_password('Admin@123')
    u.save()
    return u


VALID_STUDENT_DATA = {
    'username':          'newstudent',
    'password':          'StrongPass@1',
    'password2':         'StrongPass@1',
    'enrollment_number': 'EN2024TEST',
    'full_name':         'Test Student',
    'date_of_birth':     '2000-05-15',
    'gender':            'M',
    'email':             'newstudent@test.com',
    'phone_number':      '9876543210',
    'address':           '123 Test Street',
    'semester':          '1',
    'admission_date':    '2024-07-01',
}


class StudentCreateTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin  = make_admin()
        self.course = make_course()
        self.client.force_login(self.admin)
        self.url = reverse('students:create')
        self.data = {**VALID_STUDENT_DATA, 'course': self.course.pk}

    def test_create_page_loads(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'password2')

    def test_valid_student_creation(self):
        r = self.client.post(self.url, self.data, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Student.objects.filter(enrollment_number='EN2024TEST').exists())
        # User created with STUDENT role
        u = User.objects.get(username='newstudent')
        self.assertEqual(u.role, User.Role.STUDENT)

    def test_duplicate_enrollment_rejected(self):
        self.client.post(self.url, self.data)
        data2 = {**self.data, 'username': 'another', 'email': 'another@test.com'}
        r = self.client.post(self.url, data2)
        self.assertEqual(Student.objects.filter(enrollment_number='EN2024TEST').count(), 1)
        self.assertContains(r, 'already in use')

    def test_duplicate_username_rejected(self):
        self.client.post(self.url, self.data)
        data2 = {**self.data, 'enrollment_number': 'EN2024X2', 'email': 'x2@test.com'}
        r = self.client.post(self.url, data2)
        self.assertContains(r, 'already taken')

    def test_password_mismatch_rejected(self):
        data = {**self.data, 'password2': 'DifferentPass@1'}
        r = self.client.post(self.url, data)
        self.assertContains(r, 'do not match')
        self.assertFalse(Student.objects.filter(enrollment_number='EN2024TEST').exists())

    def test_invalid_semester_exceeds_course_max(self):
        data = {**self.data, 'semester': '99'}
        r = self.client.post(self.url, data)
        self.assertFalse(Student.objects.filter(enrollment_number='EN2024TEST').exists())

    def test_invalid_email_format_rejected(self):
        data = {**self.data, 'email': 'not-an-email'}
        r = self.client.post(self.url, data)
        self.assertFalse(Student.objects.filter(enrollment_number='EN2024TEST').exists())

    def test_future_dob_rejected(self):
        future = (datetime.date.today() + datetime.timedelta(days=100)).isoformat()
        data = {**self.data, 'date_of_birth': future}
        r = self.client.post(self.url, data)
        self.assertFalse(Student.objects.filter(enrollment_number='EN2024TEST').exists())

    def test_missing_required_fields(self):
        r = self.client.post(self.url, {})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Student.objects.filter(enrollment_number='EN2024TEST').exists())

    def test_weak_password_rejected(self):
        data = {**self.data, 'password': '123', 'password2': '123'}
        r = self.client.post(self.url, data)
        self.assertFalse(Student.objects.filter(enrollment_number='EN2024TEST').exists())

    def test_creation_atomic_no_orphan_user(self):
        """If student save fails, User should NOT be created."""
        # Force student failure by using invalid course id
        data = {**self.data, 'course': 99999}
        self.client.post(self.url, data)
        self.assertFalse(User.objects.filter(username='newstudent').exists())


class StudentEditTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin  = make_admin()
        self.course = make_course()
        self.client.force_login(self.admin)

        # Create a student to edit
        u = User.objects.create_user(
            username='edit_stu', password='Edit@1234',
            email='edit_stu@test.com', role=User.Role.STUDENT,
        )
        self.student = Student.objects.create(
            user=u, enrollment_number='EDIT001',
            full_name='Edit Student', date_of_birth=datetime.date(1999, 1, 1),
            gender='F', email='edit_stu@test.com', phone_number='9000000001',
            address='Edit Addr', course=self.course, semester=1,
            admission_date=datetime.date(2023, 7, 1),
        )

    def test_edit_page_loads(self):
        r = self.client.get(reverse('students:edit', args=[self.student.pk]))
        self.assertEqual(r.status_code, 200)

    def test_edit_updates_name(self):
        r = self.client.post(reverse('students:edit', args=[self.student.pk]), {
            'full_name':      'Updated Name',
            'date_of_birth':  '1999-01-01',
            'gender':         'F',
            'email':          'edit_stu@test.com',
            'phone_number':   '9000000001',
            'address':        'New Address',
            'course':         self.course.pk,
            'semester':       '1',
            'admission_date': '2023-07-01',
        }, follow=True)
        self.student.refresh_from_db()
        self.assertEqual(self.student.full_name, 'Updated Name')

    def test_edit_does_not_reset_password(self):
        old_hash = self.student.user.password
        self.client.post(reverse('students:edit', args=[self.student.pk]), {
            'full_name':      'Edit Student',
            'date_of_birth':  '1999-01-01',
            'gender':         'F',
            'email':          'edit_stu@test.com',
            'phone_number':   '9000000001',
            'address':        'Edit Addr',
            'course':         self.course.pk,
            'semester':       '1',
            'admission_date': '2023-07-01',
        })
        self.student.user.refresh_from_db()
        self.assertEqual(self.student.user.password, old_hash)

    def test_deactivate_student(self):
        r = self.client.post(reverse('students:deactivate', args=[self.student.pk]), follow=True)
        self.student.user.refresh_from_db()
        self.assertFalse(self.student.user.is_active)

    def test_activate_student(self):
        self.student.user.is_active = False
        self.student.user.save()
        r = self.client.post(reverse('students:activate', args=[self.student.pk]), follow=True)
        self.student.user.refresh_from_db()
        self.assertTrue(self.student.user.is_active)
