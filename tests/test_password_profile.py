"""
Tests: Password change and profile editing for all roles.
"""
import datetime
from django.test import TestCase, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.academics.models import Course
from apps.students.models import Student
from apps.faculty.models import Faculty


def _admin():
    u, _ = User.objects.get_or_create(
        username='adm_pw',
        defaults={'email': 'adm_pw@t.com', 'role': User.Role.ADMIN, 'is_staff': True}
    )
    u.set_password('Admin@1234'); u.save()
    return u


def _faculty():
    u, _ = User.objects.get_or_create(
        username='fac_pw',
        defaults={'email': 'fac_pw@t.com', 'role': User.Role.FACULTY}
    )
    u.set_password('Fac@1234'); u.save()
    Faculty.objects.get_or_create(
        employee_id='PWFAC001',
        defaults={
            'user': u, 'full_name': 'PW Fac', 'email': 'fac_pw@t.com',
            'phone_number': '9876540060', 'department': 'CS',
            'designation': 'Lec', 'joining_date': datetime.date(2020, 1, 1),
            'qualification': 'MTech',
        }
    )
    return u


def _student():
    course, _ = Course.objects.get_or_create(
        course_code='PWTEST',
        defaults={'course_name': 'PW Course', 'duration': 2, 'total_semesters': 4, 'is_active': True}
    )
    u, _ = User.objects.get_or_create(
        username='stu_pw',
        defaults={'email': 'stu_pw@t.com', 'role': User.Role.STUDENT}
    )
    u.set_password('Stu@1234'); u.save()
    Student.objects.get_or_create(
        enrollment_number='ENPW001',
        defaults={
            'user': u, 'full_name': 'PW Student',
            'date_of_birth': datetime.date(2000, 1, 1),
            'gender': 'F', 'email': 'stu_pw@t.com', 'phone_number': '9876540061',
            'address': 'Addr', 'course': course, 'semester': 1,
            'admission_date': datetime.date(2023, 7, 1),
        }
    )
    return u


class PasswordChangeTests(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = _admin()
        self.faculty = _faculty()
        self.student = _student()
        self.url     = reverse('accounts:password_change')

    def test_password_change_page_loads_for_admin(self):
        self.client.force_login(self.admin)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_password_change_page_loads_for_faculty(self):
        self.client.force_login(self.faculty)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_password_change_page_loads_for_student(self):
        self.client.force_login(self.student)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_admin_can_change_password(self):
        self.client.force_login(self.admin)
        r = self.client.post(self.url, {
            'old_password':  'Admin@1234',
            'new_password1': 'NewAdmin@5678',
            'new_password2': 'NewAdmin@5678',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password('NewAdmin@5678'))

    def test_wrong_old_password_rejected(self):
        self.client.force_login(self.student)
        r = self.client.post(self.url, {
            'old_password':  'WrongPassword',
            'new_password1': 'NewPass@1234',
            'new_password2': 'NewPass@1234',
        })
        self.assertEqual(r.status_code, 200)
        self.student.refresh_from_db()
        self.assertFalse(self.student.check_password('NewPass@1234'))

    def test_mismatched_new_passwords_rejected(self):
        self.client.force_login(self.student)
        r = self.client.post(self.url, {
            'old_password':  'Stu@1234',
            'new_password1': 'NewPass@1234',
            'new_password2': 'DiffPass@9999',
        })
        self.assertEqual(r.status_code, 200)

    def test_session_preserved_after_password_change(self):
        """User should stay logged in after changing password."""
        self.client.force_login(self.admin)
        self.client.post(self.url, {
            'old_password':  'Admin@1234',
            'new_password1': 'BrandNew@999',
            'new_password2': 'BrandNew@999',
        })
        # Should still be authenticated
        r = self.client.get(reverse('dashboard:admin'))
        self.assertEqual(r.status_code, 200)

    def test_unauthenticated_redirected_to_login(self):
        r = self.client.get(self.url, follow=True)
        self.assertIn('/accounts/login/', r.redirect_chain[0][0])


class ProfileEditTests(TestCase):
    def setUp(self):
        self.client  = Client()
        self.faculty = _faculty()
        self.student = _student()

    def test_student_profile_edit_page_loads(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('students:profile_edit'))
        self.assertEqual(r.status_code, 200)

    def test_student_can_update_phone(self):
        self.client.force_login(self.student)
        r = self.client.post(reverse('students:profile_edit'), {
            'phone_number': '9111111111',
            'address':      'New Address Here',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        from apps.students.models import Student as S
        stu = S.objects.get(user=self.student)
        self.assertEqual(stu.phone_number, '9111111111')

    def test_student_cannot_change_enrollment_via_profile_edit(self):
        """Profile edit form does not include enrollment_number field."""
        self.client.force_login(self.student)
        # Attempt to POST enrollment_number in body — it should be ignored
        self.client.post(reverse('students:profile_edit'), {
            'phone_number':      '9111111112',
            'address':           'Addr',
            'enrollment_number': 'HACKED',
        })
        from apps.students.models import Student as S
        stu = S.objects.get(user=self.student)
        self.assertNotEqual(stu.enrollment_number, 'HACKED')

    def test_faculty_profile_edit_page_loads(self):
        self.client.force_login(self.faculty)
        r = self.client.get(reverse('faculty:profile_edit'))
        self.assertEqual(r.status_code, 200)

    def test_admin_profile_edit_page_loads(self):
        admin = User.objects.create_user(
            username='adm_prof', password='Admin@999',
            email='adm_prof@t.com', role=User.Role.ADMIN, is_staff=True,
        )
        self.client.force_login(admin)
        r = self.client.get(reverse('accounts:admin_profile'))
        self.assertEqual(r.status_code, 200)
