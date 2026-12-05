from django import forms
from .models import BankTransaction


class BankTransactionForm(forms.ModelForm):
    class Meta:
        model = BankTransaction
        fields = ("customer", "bank_name", "transaction_reference", "amount", "transaction_date", "notes")
        widgets = {
            "customer": forms.Select(attrs={"class": "form-select"}),
            "bank_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Commercial Bank of Ethiopia"}),
            "transaction_reference": forms.TextInput(attrs={"class": "form-control"}),
            "amount": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "transaction_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }


class PaymentAllocationForm(forms.Form):
    bill_id = forms.IntegerField(widget=forms.HiddenInput())
    amount = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
    )
