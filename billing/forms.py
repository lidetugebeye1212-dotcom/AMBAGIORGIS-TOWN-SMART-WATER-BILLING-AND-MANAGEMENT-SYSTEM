from django import forms
from .models import BillingPeriod, Tariff, TariffSlab


class BillingPeriodForm(forms.ModelForm):
    class Meta:
        model = BillingPeriod
        fields = ("code", "name", "start_date", "end_date", "due_date", "is_closed")
        widgets = {
            "code": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. 2026-12"}),
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. December 2026"}),
            "start_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "end_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "due_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "is_closed": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class TariffForm(forms.ModelForm):
    class Meta:
        model = Tariff
        fields = ("name", "category", "fixed_charge", "effective_from", "effective_to", "is_active")
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "fixed_charge": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "effective_from": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "effective_to": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class TariffSlabForm(forms.ModelForm):
    class Meta:
        model = TariffSlab
        fields = ("min_units", "max_units", "rate_per_unit", "order")
        widgets = {
            "min_units": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "max_units": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "rate_per_unit": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "order": forms.NumberInput(attrs={"class": "form-control"}),
        }
