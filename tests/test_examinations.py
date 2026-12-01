"""
Tests: Examinations and results — create, enter marks, grade calculation, permissions.
"""
import datetime
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.academics.models import Course, Subject
from apps.students.models import Student
from apps.faculty.models import Faculty
from apps.examinations.models import Examination, Result


def _world():
    course, _ = Course.objects.get_or_create(
        course_code='EXTEST',
        defaults={'course_name': 'Exam Course', 'duration': 2, 'total_semesters': 4, 'is_active': True}
    )
    fu, _ = User.objects.get_or_create(
        username='fac_ex',
        defaults={'email': 'fac_ex@t.com', 'role': User.Role.FACULTY}
    )
    fu.set_password('Fac@1234'); fu.save()
    fac, _ = Faculty.objects.get_or_create(
        employee_id='EEX001',
        defaults={
            'user': fu, 'full_name': 'Exam Fac', 'email': 'fac_ex@t.com',
            'phone_number': '9876540020', 'department': 'CS',
            'designation': 'Lecturer', 'joining_date': datetime.date(2020, 1, 1),
            'qualification': 'MTech',
        }
    )
    subject, _ = Subject.objects.get_or_create(
        subject_code='EXSUB',
        defaults={
            'subject_name': 'Exam Sub', 'course': course,
            'semester': 1, 'assigned_faculty': fac, 'credits': 4,
        }
    )
    su, _ = User.objects.get_or_create(
        username='stu_ex',
        defaults={'email': 'stu_ex@t.com', 'role': User.Role.STUDENT}
    )
    su.set_password('Stu@1234'); su.save()
    student, _ = Student.objects.get_or_create(
        enrollment_number='ENEX001',
        defaults={
            'user': su, 'full_name': 'Exam Stu',
            'date_of_birth': datetime.date(2000, 1, 1),
            'gender': 'F', 'email': 'stu_ex@t.com', 'phone_number': '9876540021',
            'address': 'Addr', 'course': course, 'semester': 1,
            'admission_date': datetime.date(2023, 7, 1),
        }
    )
    au, _ = User.objects.get_or_create(
        username='adm_ex',
        defaults={'email': 'adm_ex@t.com', 'role': User.Role.ADMIN, 'is_staff': True}
    )
    au.set_password('Admin@123'); au.save()
    return au, fu, fac, su, student, subject, course


class ExaminationCreateTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin, self.fu, self.fac, self.su, self.student, self.subject, _ = _world()
        self.client.force_login(self.admin)

    def test_exam_list_loads(self):
        r = self.client.get(reverse('examinations:list'))
        self.assertEqual(r.status_code, 200)

    def test_admin_can_create_exam(self):
        r = self.client.post(reverse('examinations:create'), {
            'exam_name':     'Mid Term Test',
            'exam_type':     'MID_TERM',
            'subject':       self.subject.pk,
            'exam_date':     datetime.date.today().isoformat(),
            'maximum_marks': 50,
            'academic_year': '2024-25',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Examination.objects.filter(exam_name='Mid Term Test').exists())

    def test_student_cannot_create_exam(self):
        self.client.force_login(self.su)
        r = self.client.get(reverse('examinations:create'), follow=True)
        self.assertNotEqual(r.resolver_match.url_name, 'create')


class ResultEntryTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin, self.fu, self.fac, self.su, self.student, self.subject, _ = _world()
        self.exam = Examination.objects.create(
            exam_name='Final Test', exam_type='END_TERM',
            subject=self.subject,
            exam_date=datetime.date.today(),
            maximum_marks=100,
            academic_year='2024-25',
            is_published=True,
        )

    def test_faculty_can_enter_results(self):
        self.client.force_login(self.fu)
        r = self.client.post(
            reverse('examinations:enter_results', args=[self.exam.pk]),
            {f'marks_{self.student.pk}': '75', f'remarks_{self.student.pk}': 'Good'},
            follow=True,
        )
        self.assertEqual(r.status_code, 200)
        result = Result.objects.filter(examination=self.exam, student=self.student).first()
        self.assertIsNotNone(result)
        self.assertEqual(result.obtained_marks, Decimal('75'))
        self.assertEqual(result.grade, 'A')   # 75% → A

    def test_admin_can_enter_results(self):
        self.client.force_login(self.admin)
        r = self.client.post(
            reverse('examinations:enter_results', args=[self.exam.pk]),
            {f'marks_{self.student.pk}': '90', f'remarks_{self.student.pk}': ''},
            follow=True,
        )
        result = Result.objects.filter(examination=self.exam, student=self.student).first()
        self.assertIsNotNone(result)
        self.assertEqual(result.grade, 'O')   # 90% → O

    def test_marks_exceeding_maximum_rejected(self):
        self.client.force_login(self.fu)
        self.client.post(
            reverse('examinations:enter_results', args=[self.exam.pk]),
            {f'marks_{self.student.pk}': '150'},
        )
        self.assertFalse(
            Result.objects.filter(examination=self.exam, student=self.student).exists()
        )

    def test_negative_marks_rejected(self):
        self.client.force_login(self.fu)
        self.client.post(
            reverse('examinations:enter_results', args=[self.exam.pk]),
            {f'marks_{self.student.pk}': '-5'},
        )
        self.assertFalse(
            Result.objects.filter(examination=self.exam, student=self.student).exists()
        )

    def test_duplicate_result_updates_not_duplicates(self):
        self.client.force_login(self.fu)
        self.client.post(
            reverse('examinations:enter_results', args=[self.exam.pk]),
            {f'marks_{self.student.pk}': '60'},
        )
        self.client.post(
            reverse('examinations:enter_results', args=[self.exam.pk]),
            {f'marks_{self.student.pk}': '70'},
        )
        self.assertEqual(
            Result.objects.filter(examination=self.exam, student=self.student).count(), 1
        )
        self.assertEqual(
            Result.objects.get(examination=self.exam, student=self.student).obtained_marks,
            Decimal('70'),
        )

    def test_student_sees_published_results(self):
        Result.objects.create(
            examination=self.exam, student=self.student,
            obtained_marks=Decimal('82'), grade='A+',
        )
        self.client.force_login(self.su)
        r = self.client.get(reverse('examinations:student_results'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '82')
        self.assertContains(r, 'A+')

    def test_student_cannot_see_unpublished_results(self):
        self.exam.is_published = False
        self.exam.save()
        Result.objects.create(
            examination=self.exam, student=self.student,
            obtained_marks=Decimal('55'), grade='B',
        )
        self.client.force_login(self.su)
        r = self.client.get(reverse('examinations:student_results'))
        self.assertNotContains(r, '55')


class GradeCalculationTests(TestCase):
    def setUp(self):
        self.admin, self.fu, self.fac, self.su, self.student, self.subject, _ = _world()
        self.exam = Examination.objects.create(
            exam_name='Grade Test', exam_type='INTERNAL',
            subject=self.subject,
            exam_date=datetime.date.today(),
            maximum_marks=100,
            academic_year='2024-25',
        )

    def _result(self, marks):
        r, _ = Result.objects.get_or_create(
            examination=self.exam, student=self.student,
            defaults={'obtained_marks': Decimal(str(marks)), 'grade': ''}
        )
        r.obtained_marks = Decimal(str(marks))
        r.grade = r.calculate_grade()
        r.save()
        return r

    def test_grade_O(self):   self.assertEqual(self._result(95).grade, 'O')
    def test_grade_Aplus(self): self.assertEqual(self._result(85).grade, 'A+')
    def test_grade_A(self):   self.assertEqual(self._result(72).grade, 'A')
    def test_grade_Bplus(self): self.assertEqual(self._result(62).grade, 'B+')
    def test_grade_B(self):   self.assertEqual(self._result(57).grade, 'B')
    def test_grade_C(self):   self.assertEqual(self._result(52).grade, 'C')
    def test_grade_D(self):   self.assertEqual(self._result(42).grade, 'D')
    def test_grade_F(self):   self.assertEqual(self._result(30).grade, 'F')
