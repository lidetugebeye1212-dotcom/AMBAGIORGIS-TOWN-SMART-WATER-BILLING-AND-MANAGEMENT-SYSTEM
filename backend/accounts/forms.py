from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import SystemSetting, User


class StaffLoginForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Username", "autofocus": True})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control", "placeholder": "Password"})
    )


class StaffCreateForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "phone_number", "employee_id", "role", "is_active")
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control"}),
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone_number": forms.TextInput(attrs={"class": "form-control"}),
            "employee_id": forms.TextInput(attrs={"class": "form-control"}),
            "role": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class StaffUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone_number", "employee_id", "role", "is_active")
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone_number": forms.TextInput(attrs={"class": "form-control"}),
            "employee_id": forms.TextInput(attrs={"class": "form-control"}),
            "role": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class SystemSettingForm(forms.ModelForm):
    class Meta:
        model = SystemSetting
        fields = (
            "office_name",
            "allow_partial_payments",
            "allow_reader_self_approval",
            "billing_officer_manage_tariffs",
            "allow_multi_customer_telegram",
            "suspicious_consumption_multiplier",
            "otp_expiry_minutes",
            "default_due_days",
        )
        widgets = {
            "office_name": forms.TextInput(attrs={"class": "form-control"}),
            "allow_partial_payments": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "allow_reader_self_approval": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "billing_officer_manage_tariffs": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "allow_multi_customer_telegram": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "suspicious_consumption_multiplier": forms.NumberInput(attrs={"class": "form-control", "step": "0.1"}),
            "otp_expiry_minutes": forms.NumberInput(attrs={"class": "form-control"}),
            "default_due_days": forms.NumberInput(attrs={"class": "form-control"}),
        }
