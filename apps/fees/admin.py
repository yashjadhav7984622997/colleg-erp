from django.contrib import admin
from .models import Fee, FeePayment


@admin.register(Fee)
class FeeAdmin(admin.ModelAdmin):
    list_display = ['student', 'academic_year', 'total_fee', 'due_date']
    list_filter = ['academic_year']


@admin.register(FeePayment)
class FeePaymentAdmin(admin.ModelAdmin):
    list_display = ['fee', 'amount', 'payment_date', 'payment_method', 'recorded_by']
    list_filter = ['payment_method']
