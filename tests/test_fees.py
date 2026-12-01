"""
Tests: Fee records and payments — create, record payment, overpayment prevention, student view.
"""
import datetime
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.academics.models import Course
from apps.students.models import Student
from apps.fees.models import Fee, FeePayment


def _world():
    course, _ = Course.objects.get_or_create(
        course_code='FETEST',
        defaults={'course_name': 'Fee Course', 'duration': 2, 'total_semesters': 4, 'is_active': True}
    )
    au, _ = User.objects.get_or_create(
        username='adm_fee',
        defaults={'email': 'adm_fee@t.com', 'role': User.Role.ADMIN, 'is_staff': True}
    )
    au.set_password('Admin@123'); au.save()
    su, _ = User.objects.get_or_create(
        username='stu_fee',
        defaults={'email': 'stu_fee@t.com', 'role': User.Role.STUDENT}
    )
    su.set_password('Stu@1234'); su.save()
    student, _ = Student.objects.get_or_create(
        enrollment_number='ENFEE001',
        defaults={
            'user': su, 'full_name': 'Fee Student',
            'date_of_birth': datetime.date(2000, 1, 1),
            'gender': 'M', 'email': 'stu_fee@t.com', 'phone_number': '9876540030',
            'address': 'Addr', 'course': course, 'semester': 1,
            'admission_date': datetime.date(2023, 7, 1),
        }
    )
    return au, su, student


class FeeCreateTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin, self.su, self.student = _world()
        self.client.force_login(self.admin)

    def test_fee_list_loads(self):
        r = self.client.get(reverse('fees:list'))
        self.assertEqual(r.status_code, 200)

    def test_admin_can_create_fee_record(self):
        r = self.client.post(reverse('fees:create'), {
            'student':       self.student.pk,
            'academic_year': '2024-25',
            'total_fee':     '75000.00',
            'due_date':      '2025-06-30',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Fee.objects.filter(student=self.student, academic_year='2024-25').exists())

    def test_duplicate_fee_record_rejected(self):
        Fee.objects.create(
            student=self.student, academic_year='2024-25',
            total_fee=Decimal('75000'), due_date=datetime.date(2025, 6, 30),
        )
        r = self.client.post(reverse('fees:create'), {
            'student':       self.student.pk,
            'academic_year': '2024-25',
            'total_fee':     '75000.00',
            'due_date':      '2025-06-30',
        })
        self.assertEqual(Fee.objects.filter(student=self.student, academic_year='2024-25').count(), 1)


class PaymentTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin, self.su, self.student = _world()
        self.fee = Fee.objects.create(
            student=self.student, academic_year='2024-25',
            total_fee=Decimal('50000'), due_date=datetime.date(2025, 6, 30),
        )
        self.client.force_login(self.admin)

    def test_valid_payment_recorded(self):
        r = self.client.post(reverse('fees:record_payment', args=[self.fee.pk]), {
            'amount':          '25000.00',
            'payment_date':    datetime.date.today().isoformat(),
            'payment_method':  'ONLINE',
            'transaction_reference': 'TXN001',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(FeePayment.objects.filter(fee=self.fee).count(), 1)
        self.fee.refresh_from_db()
        self.assertEqual(self.fee.total_paid, Decimal('25000'))

    def test_overpayment_rejected(self):
        r = self.client.post(reverse('fees:record_payment', args=[self.fee.pk]), {
            'amount':         '99999.00',
            'payment_date':   datetime.date.today().isoformat(),
            'payment_method': 'CASH',
        })
        self.assertEqual(FeePayment.objects.filter(fee=self.fee).count(), 0)
        self.assertContains(r, 'exceeds pending')

    def test_zero_payment_rejected(self):
        r = self.client.post(reverse('fees:record_payment', args=[self.fee.pk]), {
            'amount':         '0.00',
            'payment_date':   datetime.date.today().isoformat(),
            'payment_method': 'CASH',
        })
        self.assertEqual(FeePayment.objects.filter(fee=self.fee).count(), 0)

    def test_fee_status_transitions(self):
        # Use a future due_date so status starts as UNPAID
        import datetime
        self.fee.due_date = datetime.date.today() + datetime.timedelta(days=30)
        self.fee.save()
        self.assertEqual(self.fee.status, 'UNPAID')
        FeePayment.objects.create(
            fee=self.fee, amount=Decimal('25000'),
            payment_date=datetime.date.today(),
            payment_method='CASH', recorded_by=self.admin,
        )
        self.assertEqual(self.fee.status, 'PARTIALLY_PAID')
        FeePayment.objects.create(
            fee=self.fee, amount=Decimal('25000'),
            payment_date=datetime.date.today(),
            payment_method='CASH', recorded_by=self.admin,
        )
        self.assertEqual(self.fee.status, 'PAID')

    def test_student_views_own_fees(self):
        self.client.force_login(self.su)
        r = self.client.get(reverse('fees:student_fees'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '50000')

    def test_student_cannot_record_payment(self):
        self.client.force_login(self.su)
        r = self.client.get(reverse('fees:record_payment', args=[self.fee.pk]), follow=True)
        # admin_required should redirect
        self.assertNotIn(b'Record Payment', r.content)
