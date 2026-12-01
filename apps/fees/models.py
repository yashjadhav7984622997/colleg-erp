from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from apps.students.models import Student
from apps.accounts.models import User


class Fee(models.Model):
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='fees')
    academic_year = models.CharField(max_length=20, help_text='e.g. 2024-25')
    total_fee = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))]
    )
    due_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [['student', 'academic_year']]
        ordering = ['-academic_year']

    def __str__(self):
        return f'{self.student.enrollment_number} - {self.academic_year}'

    @property
    def total_paid(self):
        return self.payments.aggregate(
            total=models.Sum('amount')
        )['total'] or Decimal('0.00')

    @property
    def pending_amount(self):
        return self.total_fee - self.total_paid

    @property
    def status(self):
        paid = self.total_paid
        if paid >= self.total_fee:
            return 'PAID'
        elif paid > 0:
            return 'PARTIALLY_PAID'
        elif self.due_date < timezone.now().date():
            return 'OVERDUE'
        else:
            return 'UNPAID'


class FeePayment(models.Model):
    PAYMENT_METHOD_CHOICES = [
        ('CASH', 'Cash'),
        ('ONLINE', 'Online Transfer'),
        ('CHEQUE', 'Cheque'),
        ('DD', 'Demand Draft'),
        ('UPI', 'UPI'),
    ]

    fee = models.ForeignKey(Fee, on_delete=models.PROTECT, related_name='payments')
    amount = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    payment_date = models.DateField()
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHOD_CHOICES)
    transaction_reference = models.CharField(max_length=100, blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='recorded_payments')
    remarks = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-payment_date', '-created_at']

    def __str__(self):
        return f'{self.fee.student.enrollment_number} - ₹{self.amount} on {self.payment_date}'
