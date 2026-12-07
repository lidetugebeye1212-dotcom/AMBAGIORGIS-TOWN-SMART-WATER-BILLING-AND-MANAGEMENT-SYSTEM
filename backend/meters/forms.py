from django import forms
from .models import MeterReading, WaterMeter


class WaterMeterForm(forms.ModelForm):
    class Meta:
        model = WaterMeter
        fields = ("meter_number", "customer", "installation_date", "initial_reading", "status", "serial_number", "notes")
        widgets = {
            "meter_number": forms.TextInput(attrs={"class": "form-control"}),
            "customer": forms.Select(attrs={"class": "form-select"}),
            "installation_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "initial_reading": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "serial_number": forms.TextInput(attrs={"class": "form-control"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }


class MeterReplacementForm(forms.Form):
    new_meter_number = forms.CharField(max_length=50, widget=forms.TextInput(attrs={"class": "form-control"}))
    serial_number = forms.CharField(max_length=64, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    replacement_date = forms.DateField(widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}))
    old_meter_final_reading = forms.DecimalField(max_digits=12, decimal_places=2, widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}))
    new_meter_initial_reading = forms.DecimalField(max_digits=12, decimal_places=2, initial="0.00", widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}))
    reason = forms.CharField(widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}))


class MeterReadingForm(forms.ModelForm):
    class Meta:
        model = MeterReading
        fields = ("meter", "billing_period", "reading_date", "current_reading", "is_reset_or_replacement", "photo", "remarks")
        widgets = {
            "meter": forms.Select(attrs={"class": "form-select"}),
            "billing_period": forms.Select(attrs={"class": "form-select"}),
            "reading_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "current_reading": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "is_reset_or_replacement": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "photo": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "remarks": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["meter"].queryset = WaterMeter.objects.filter(status=WaterMeter.Status.ACTIVE).select_related("customer")
