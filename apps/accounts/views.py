from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from django import forms as django_forms
from .forms import LoginForm
from .decorators import login_required_custom


# ─────────────────────────────────────────────────────────────────────────────
# Auth
# ─────────────────────────────────────────────────────────────────────────────

@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:index')

    form = LoginForm(request, data=request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.get_user()
            if not user.is_active:
                messages.error(request, 'Your account has been deactivated. Please contact admin.')
                return render(request, 'auth/login.html', {'form': LoginForm()})
            login(request, user)
            next_url = request.GET.get('next', '')
            return redirect(next_url if next_url else 'dashboard:index')
        else:
            messages.error(request, 'Invalid username or password.')

    return render(request, 'auth/login.html', {'form': form})


@require_http_methods(["POST"])
def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('accounts:login')


# ─────────────────────────────────────────────────────────────────────────────
# Password change — all roles
# ─────────────────────────────────────────────────────────────────────────────

@login_required_custom
def password_change(request):
    form = PasswordChangeForm(user=request.user, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        # Keep user logged in after password change
        update_session_auth_hash(request, form.user)
        messages.success(request, 'Password changed successfully.')
        return redirect('dashboard:index')

    return render(request, 'accounts/password_change.html', {
        'form': form, 'title': 'Change Password',
    })


# ─────────────────────────────────────────────────────────────────────────────
# Admin profile edit
# ─────────────────────────────────────────────────────────────────────────────

class AdminProfileForm(django_forms.ModelForm):
    class Meta:
        from .models import User
        model  = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': django_forms.TextInput(attrs={'class': 'form-control'}),
            'last_name':  django_forms.TextInput(attrs={'class': 'form-control'}),
            'email':      django_forms.EmailInput(attrs={'class': 'form-control'}),
        }

    def clean_email(self):
        from .models import User
        email = self.cleaned_data['email'].strip().lower()
        qs = User.objects.filter(email=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise django_forms.ValidationError('This email is already in use.')
        return email


@login_required_custom
def admin_profile_edit(request):
    if not request.user.is_admin_role:
        messages.error(request, 'Access denied.')
        return redirect('dashboard:index')

    form = AdminProfileForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Profile updated successfully.')
        return redirect('accounts:admin_profile')

    return render(request, 'accounts/admin_profile.html', {
        'form': form, 'title': 'Edit Profile',
    })


# ─────────────────────────────────────────────────────────────────────────────
# Error handlers
# ─────────────────────────────────────────────────────────────────────────────

def error_403(request, exception=None):
    return render(request, 'errors/403.html', status=403)


def error_404(request, exception=None):
    return render(request, 'errors/404.html', status=404)


def error_500(request):
    return render(request, 'errors/500.html', status=500)
