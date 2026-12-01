from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.core.paginator import Paginator
from django import forms as django_forms
from apps.accounts.decorators import admin_required, login_required_custom
from apps.students.models import Student
from .models import Fee, FeePayment


class FeeForm(django_forms.ModelForm):
    class Meta:
        model = Fee
        fields = ['student', 'academic_year', 'total_fee', 'due_date']
        widgets = {
            'student': django_forms.Select(attrs={'class': 'form-select'}),
            'academic_year': django_forms.TextInput(attrs={'class': 'form-control', 'placeholder': '2024-25'}),
            'total_fee': django_forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'step': '0.01'}),
            'due_date': django_forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def clean(self):
        cleaned = super().clean()
        student = cleaned.get('student')
        academic_year = cleaned.get('academic_year', '').strip()
        if student and academic_year:
            qs = Fee.objects.filter(student=student, academic_year=academic_year)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise django_forms.ValidationError('A fee record for this student and academic year already exists.')
        return cleaned


class PaymentForm(django_forms.ModelForm):
    class Meta:
        model = FeePayment
        fields = ['amount', 'payment_date', 'payment_method', 'transaction_reference', 'remarks']
        widgets = {
            'amount': django_forms.NumberInput(attrs={'class': 'form-control', 'min': '0.01', 'step': '0.01'}),
            'payment_date': django_forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'payment_method': django_forms.Select(attrs={'class': 'form-select'}),
            'transaction_reference': django_forms.TextInput(attrs={'class': 'form-control'}),
            'remarks': django_forms.TextInput(attrs={'class': 'form-control'}),
        }


@admin_required
def fee_list(request):
    fees = Fee.objects.select_related('student__course').all()
    search = request.GET.get('search', '').strip()
    if search:
        fees = fees.filter(student__full_name__icontains=search) | fees.filter(student__enrollment_number__icontains=search)
    
    paginator = Paginator(fees, 15)
    page = paginator.get_page(request.GET.get('page', 1))
    return render(request, 'admin_panel/fees/list.html', {
        'fees': page, 'search': search, 'title': 'Fee Records'
    })


@admin_required
def fee_create(request):
    form = FeeForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Fee record created.')
        return redirect('fees:list')
    return render(request, 'admin_panel/fees/form.html', {'form': form, 'title': 'Create Fee Record'})


@admin_required
def fee_detail(request, pk):
    fee = get_object_or_404(Fee.objects.select_related('student'), pk=pk)
    payments = fee.payments.select_related('recorded_by').all()
    return render(request, 'admin_panel/fees/detail.html', {
        'fee': fee, 'payments': payments, 'title': 'Fee Details'
    })


@admin_required
def record_payment(request, fee_id):
    fee = get_object_or_404(Fee, pk=fee_id)
    
    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            amount = form.cleaned_data['amount']
            if amount <= 0:
                form.add_error('amount', 'Amount must be positive.')
            elif amount > fee.pending_amount:
                form.add_error('amount', f'Amount (₹{amount}) exceeds pending balance (₹{fee.pending_amount}).')
            else:
                with transaction.atomic():
                    payment = form.save(commit=False)
                    payment.fee = fee
                    payment.recorded_by = request.user
                    payment.save()
                messages.success(request, f'Payment of ₹{amount} recorded successfully.')
                return redirect('fees:detail', pk=fee_id)
    else:
        form = PaymentForm()
    
    return render(request, 'admin_panel/fees/payment_form.html', {
        'form': form, 'fee': fee, 'title': 'Record Payment'
    })


@login_required_custom
def student_fees(request):
    if not request.user.is_student_role:
        return redirect('dashboard:index')
    student = get_object_or_404(Student, user=request.user)
    fees = Fee.objects.filter(student=student).prefetch_related('payments').order_by('-academic_year')
    return render(request, 'student/fees.html', {'fees': fees, 'title': 'My Fees'})
