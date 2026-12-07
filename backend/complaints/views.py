from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import DetailView, ListView

from accounts.models import User
from accounts.permissions import RoleRequiredMixin
from .forms import ComplaintUpdateForm
from .models import Complaint
from .services import update_complaint


class ComplaintListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = Complaint
    template_name = "complaints/complaint_list.html"
    context_object_name = "complaints"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("customer", "assigned_to")
        status = self.request.GET.get("status", "").strip()
        category = self.request.GET.get("category", "").strip()
        if status:
            qs = qs.filter(status=status)
        if category:
            qs = qs.filter(category=category)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = Complaint.Status.choices
        ctx["categories"] = Complaint.Category.choices
        return ctx


class ComplaintDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = Complaint
    template_name = "complaints/complaint_detail.html"
    context_object_name = "complaint"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form"] = ComplaintUpdateForm(instance=self.object)
        return ctx

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form = ComplaintUpdateForm(request.POST, instance=self.object)
        if form.is_valid():
            try:
                update_complaint(
                    complaint=self.object,
                    actor=request.user,
                    status=form.cleaned_data["status"],
                    assigned_to=form.cleaned_data["assigned_to"],
                    resolution_notes=form.cleaned_data["resolution_notes"],
                    request=request,
                )
                messages.success(request, f"Complaint {self.object.complaint_number} updated.")
            except (ValidationError, PermissionDenied) as exc:
                messages.error(request, str(exc))
        return redirect("complaints:detail", pk=self.object.pk)
