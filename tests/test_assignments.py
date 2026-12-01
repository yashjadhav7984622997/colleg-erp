"""
Tests: Assignment lifecycle — admin view, faculty create, student submit/resubmit.
"""
import datetime
from django.test import TestCase, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.academics.models import Course, Subject
from apps.students.models import Student
from apps.faculty.models import Faculty
from apps.assignments.models import Assignment, AssignmentSubmission


def _course():
    c, _ = Course.objects.get_or_create(
        course_code='ASSTEST',
        defaults={'course_name': 'Assign Course', 'duration': 2, 'total_semesters': 4, 'is_active': True}
    )
    return c


def _make_faculty(uname='fac_a'):
    u, _ = User.objects.get_or_create(
        username=uname,
        defaults={'email': f'{uname}@t.com', 'role': User.Role.FACULTY}
    )
    u.set_password('Fac@1234')
    u.save()
    f, _ = Faculty.objects.get_or_create(
        employee_id=f'EF_{uname}',
        defaults={
            'user': u, 'full_name': 'Test Fac', 'email': f'{uname}@t.com',
            'phone_number': '9876540001', 'department': 'CS',
            'designation': 'Lecturer', 'joining_date': datetime.date(2020, 1, 1),
            'qualification': 'MTech',
        }
    )
    return u, f


def _make_student(uname='stu_a', course=None):
    if not course:
        course = _course()
    u, _ = User.objects.get_or_create(
        username=uname,
        defaults={'email': f'{uname}@t.com', 'role': User.Role.STUDENT}
    )
    u.set_password('Stu@1234')
    u.save()
    s, _ = Student.objects.get_or_create(
        enrollment_number=f'EN_{uname}',
        defaults={
            'user': u, 'full_name': 'Test Stu', 'date_of_birth': datetime.date(2000, 1, 1),
            'gender': 'M', 'email': f'{uname}@t.com', 'phone_number': '9876540002',
            'address': 'Addr', 'course': course, 'semester': 1,
            'admission_date': datetime.date(2023, 7, 1),
        }
    )
    return u, s


def _make_subject(course=None, fac=None):
    if not course:
        course = _course()
    s, _ = Subject.objects.get_or_create(
        subject_code='SUBTEST',
        defaults={
            'subject_name': 'Test Subject', 'course': course,
            'semester': 1, 'assigned_faculty': fac, 'credits': 3,
        }
    )
    if fac and s.assigned_faculty != fac:
        s.assigned_faculty = fac
        s.save()
    return s


def _make_admin(uname='adm_a'):
    u, _ = User.objects.get_or_create(
        username=uname,
        defaults={'email': f'{uname}@t.com', 'role': User.Role.ADMIN, 'is_staff': True}
    )
    u.set_password('Admin@123')
    u.save()
    return u


class AdminAssignmentTests(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = _make_admin()
        self.client.force_login(self.admin)
        self.course  = _course()
        _, self.fac  = _make_faculty()
        self.subject = _make_subject(self.course, self.fac)

    def test_admin_can_view_all_assignments(self):
        r = self.client.get(reverse('assignments:admin_list'))
        self.assertEqual(r.status_code, 200)

    def test_admin_create_page_loads(self):
        r = self.client.get(reverse('assignments:create_admin'))
        self.assertEqual(r.status_code, 200)

    def test_admin_can_create_assignment(self):
        today = datetime.date.today()
        r = self.client.post(reverse('assignments:create_admin'), {
            'title':         'Admin Assignment',
            'description':   'Test description',
            'subject':       self.subject.pk,
            'assigned_date': today.isoformat(),
            'due_date':      (today + datetime.timedelta(days=7)).isoformat(),
            'max_marks':     20,
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Assignment.objects.filter(title='Admin Assignment').exists())

    def test_due_before_assigned_rejected(self):
        today = datetime.date.today()
        self.client.post(reverse('assignments:create_admin'), {
            'title':         'Bad Dates',
            'description':   'x',
            'subject':       self.subject.pk,
            'assigned_date': today.isoformat(),
            'due_date':      (today - datetime.timedelta(days=1)).isoformat(),
            'max_marks':     10,
        })
        self.assertFalse(Assignment.objects.filter(title='Bad Dates').exists())


class FacultyAssignmentTests(TestCase):
    def setUp(self):
        self.client   = Client()
        self.course   = _course()
        self.fu, self.fac = _make_faculty('fac_b')
        self.subject  = _make_subject(self.course, self.fac)
        self.client.force_login(self.fu)

    def test_faculty_create_page_loads(self):
        r = self.client.get(reverse('assignments:create'))
        self.assertEqual(r.status_code, 200)

    def test_faculty_can_create_assignment(self):
        today = datetime.date.today()
        r = self.client.post(reverse('assignments:create'), {
            'title':         'Fac Assignment',
            'description':   'desc',
            'subject':       self.subject.pk,
            'assigned_date': today.isoformat(),
            'due_date':      (today + datetime.timedelta(days=5)).isoformat(),
            'max_marks':     15,
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Assignment.objects.filter(title='Fac Assignment').exists())
        a = Assignment.objects.get(title='Fac Assignment')
        self.assertEqual(a.assigned_by, self.fac)

    def test_faculty_cannot_create_for_unassigned_subject(self):
        _, fac2 = _make_faculty('fac_other')
        other_sub = Subject.objects.create(
            subject_code='OTHER01', subject_name='Other',
            course=self.course, semester=2,
            assigned_faculty=fac2, credits=3,
        )
        today = datetime.date.today()
        self.client.post(reverse('assignments:create'), {
            'title':         'Hacked',
            'description':   'd',
            'subject':       other_sub.pk,
            'assigned_date': today.isoformat(),
            'due_date':      (today + datetime.timedelta(days=3)).isoformat(),
            'max_marks':     10,
        })
        self.assertFalse(Assignment.objects.filter(title='Hacked').exists())

    def test_faculty_no_subjects_redirects_with_warning(self):
        fu2, _ = _make_faculty('fac_nosub')
        # Create faculty with no subjects
        self.client.force_login(fu2)
        r = self.client.get(reverse('assignments:create'), follow=True)
        # Should redirect with warning
        self.assertIn(b'no assigned subjects', r.content.lower())


class StudentSubmissionTests(TestCase):
    def setUp(self):
        self.client  = Client()
        self.course  = _course()
        _, self.fac  = _make_faculty('fac_c')
        self.subject = _make_subject(self.course, self.fac)
        self.su, self.student = _make_student('stu_b', self.course)
        self.client.force_login(self.su)

        today = datetime.date.today()
        self.assignment = Assignment.objects.create(
            title='Submit Test',
            description='Submit me',
            subject=self.subject,
            assigned_by=self.fac,
            assigned_date=today,
            due_date=today + datetime.timedelta(days=7),
            max_marks=20,
            allow_resubmission=True,
        )

    def test_student_sees_assignment(self):
        r = self.client.get(reverse('assignments:student_list'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Submit Test')

    def test_student_can_submit(self):
        r = self.client.post(
            reverse('assignments:submit', args=[self.assignment.pk]),
            {'submission_text': 'My answer'},
            follow=True,
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(AssignmentSubmission.objects.filter(
            assignment=self.assignment, student=self.student
        ).exists())

    def test_student_can_resubmit_when_allowed(self):
        # First submission
        self.client.post(
            reverse('assignments:submit', args=[self.assignment.pk]),
            {'submission_text': 'First'},
        )
        # Resubmit
        r = self.client.post(
            reverse('assignments:submit', args=[self.assignment.pk]),
            {'submission_text': 'Updated answer'},
            follow=True,
        )
        self.assertEqual(r.status_code, 200)
        # Only one record (updated, not duplicated)
        self.assertEqual(
            AssignmentSubmission.objects.filter(
                assignment=self.assignment, student=self.student
            ).count(), 1
        )
        sub = AssignmentSubmission.objects.get(assignment=self.assignment, student=self.student)
        self.assertEqual(sub.status, 'RESUBMITTED')
        self.assertEqual(sub.submission_text, 'Updated answer')

    def test_student_cannot_resubmit_when_disabled(self):
        self.assignment.allow_resubmission = False
        self.assignment.save()
        self.client.post(
            reverse('assignments:submit', args=[self.assignment.pk]),
            {'submission_text': 'First sub'},
        )
        r = self.client.post(
            reverse('assignments:submit', args=[self.assignment.pk]),
            {'submission_text': 'Second sub'},
            follow=True,
        )
        # Still only one submission
        self.assertEqual(
            AssignmentSubmission.objects.filter(
                assignment=self.assignment, student=self.student
            ).count(), 1
        )

    def test_student_cannot_submit_past_deadline(self):
        self.assignment.due_date = datetime.date.today() - datetime.timedelta(days=1)
        self.assignment.allow_resubmission = False
        self.assignment.save()
        r = self.client.post(
            reverse('assignments:submit', args=[self.assignment.pk]),
            {'submission_text': 'Late answer'},
            follow=True,
        )
        self.assertFalse(
            AssignmentSubmission.objects.filter(
                assignment=self.assignment, student=self.student
            ).exists()
        )

    def test_student_cannot_submit_ineligible_assignment(self):
        # Create a subject for a different semester
        other_subject = Subject.objects.create(
            subject_code='OTH02', subject_name='Other Sub',
            course=self.course, semester=3,
            assigned_faculty=self.fac, credits=3,
        )
        today = datetime.date.today()
        other_assign = Assignment.objects.create(
            title='Not For Me', description='d',
            subject=other_subject, assigned_by=self.fac,
            assigned_date=today, due_date=today + datetime.timedelta(days=5),
            max_marks=10,
        )
        r = self.client.post(
            reverse('assignments:submit', args=[other_assign.pk]),
            {'submission_text': 'Hack'},
            follow=True,
        )
        self.assertFalse(
            AssignmentSubmission.objects.filter(assignment=other_assign, student=self.student).exists()
        )
