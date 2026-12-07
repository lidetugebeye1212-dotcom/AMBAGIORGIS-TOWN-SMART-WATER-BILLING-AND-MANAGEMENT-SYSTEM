from django import forms
from accounts.models import User
from .models import Complaint


class ComplaintUpdateForm(forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ("status", "assigned_to", "resolution_notes")
        widgets = {
            "status": forms.Select(attrs={"class": "form-select"}),
            "assigned_to": forms.Select(attrs={"class": "form-select"}),
            "resolution_notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = User.objects.filter(is_active=True)
        self.fields["assigned_to"].required = False
