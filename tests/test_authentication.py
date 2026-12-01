"""
Tests: Authentication — login, logout, role redirect, inactive account.
"""
import datetime
from django.test import TestCase, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.academics.models import Course
from apps.students.models import Student
from apps.faculty.models import Faculty


def make_admin(username='admin_test'):
    u = User.objects.create_user(
        username=username, password='Admin@123',
        email=f'{username}@test.com',
        role=User.Role.ADMIN, is_staff=True,
    )
    return u


def make_faculty(username='fac_test'):
    u = User.objects.create_user(
        username=username, password='Faculty@123',
        email=f'{username}@test.com',
        role=User.Role.FACULTY,
    )
    Faculty.objects.create(
        user=u, employee_id=f'EMP_{username}',
        full_name='Test Faculty', email=f'{username}@test.com',
        phone_number='9876543210', department='CS',
        designation='Lecturer', joining_date=datetime.date(2020, 1, 1),
        qualification='MTech',
    )
    return u


def make_student(username='stu_test', course=None):
    if course is None:
        course, _ = Course.objects.get_or_create(
            course_code='TCODE',
            defaults={
                'course_name': 'Test Course',
                'duration': 2,
                'total_semesters': 4,
                'is_active': True,
            }
        )
    u = User.objects.create_user(
        username=username, password='Student@123',
        email=f'{username}@test.com',
        role=User.Role.STUDENT,
    )
    Student.objects.create(
        user=u,
        enrollment_number=f'EN_{username}',
        full_name='Test Student',
        date_of_birth=datetime.date(2000, 1, 1),
        gender='M',
        email=f'{username}@test.com',
        phone_number='9876543210',
        address='Test Address',
        course=course,
        semester=1,
        admission_date=datetime.date(2023, 7, 1),
    )
    return u


class LoginTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin   = make_admin()
        self.faculty = make_faculty()
        self.student = make_student()

    def test_login_page_loads(self):
        r = self.client.get(reverse('accounts:login'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Sign In')

    def test_admin_login_redirects_to_admin_dashboard(self):
        r = self.client.post(reverse('accounts:login'),
                             {'username': 'admin_test', 'password': 'Admin@123'}, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertRedirects(r, reverse('dashboard:admin'))

    def test_faculty_login_redirects_to_faculty_dashboard(self):
        r = self.client.post(reverse('accounts:login'),
                             {'username': 'fac_test', 'password': 'Faculty@123'}, follow=True)
        self.assertRedirects(r, reverse('dashboard:faculty'))

    def test_student_login_redirects_to_student_dashboard(self):
        r = self.client.post(reverse('accounts:login'),
                             {'username': 'stu_test', 'password': 'Student@123'}, follow=True)
        self.assertRedirects(r, reverse('dashboard:student'))

    def test_invalid_credentials_rejected(self):
        r = self.client.post(reverse('accounts:login'),
                             {'username': 'admin_test', 'password': 'WrongPass'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.context['user'].is_authenticated)

    def test_inactive_user_cannot_login(self):
        self.admin.is_active = False
        self.admin.save()
        r = self.client.post(reverse('accounts:login'),
                             {'username': 'admin_test', 'password': 'Admin@123'}, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.wsgi_request.user.is_authenticated)

    def test_logout_requires_post(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse('accounts:logout'))
        self.assertEqual(r.status_code, 405)   # Method Not Allowed

    def test_logout_via_post_redirects_to_login(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('accounts:logout'), follow=True)
        self.assertRedirects(r, reverse('accounts:login'))
        self.assertFalse(r.wsgi_request.user.is_authenticated)

    def test_unauthenticated_dashboard_redirects_to_login(self):
        r = self.client.get(reverse('dashboard:admin'), follow=True)
        self.assertIn('/accounts/login/', r.redirect_chain[0][0])


class RoleAuthorizationTests(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_admin('adm2')
        self.faculty = make_faculty('fac2')
        self.student = make_student('stu2')

    def test_student_cannot_access_admin_dashboard(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('dashboard:admin'), follow=True)
        # Should redirect away, not show admin dashboard
        self.assertNotEqual(r.resolver_match.url_name, 'admin')

    def test_student_cannot_access_student_list(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('students:list'), follow=True)
        # admin_required redirects non-admin users away; student list page must not be shown
        final_url = r.redirect_chain[-1][0] if r.redirect_chain else ''
        self.assertNotIn('/students/', final_url)
        self.assertNotIn(b'Student Management', r.content)

    def test_faculty_cannot_access_admin_dashboard(self):
        self.client.force_login(self.faculty)
        r = self.client.get(reverse('dashboard:admin'), follow=True)
        self.assertNotIn(b'Admin Dashboard', r.content)

    def test_admin_can_access_admin_dashboard(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse('dashboard:admin'))
        self.assertEqual(r.status_code, 200)
