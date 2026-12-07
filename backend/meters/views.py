from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView

from accounts.models import User
from accounts.permissions import RoleRequiredMixin, role_required
from audit.services import log_action
from .forms import MeterReadingForm, MeterReplacementForm, WaterMeterForm
from .models import MeterReading, WaterMeter
from .services import approve_meter_reading, reject_meter_reading, replace_water_meter, submit_meter_reading


class WaterMeterListView(RoleRequiredMixin, ListView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.BILLING_OFFICER,
        User.Role.METER_READER,
        User.Role.PAYMENT_OFFICER,
    )
    model = WaterMeter
    template_name = "meters/meter_list.html"
    context_object_name = "meters"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("customer")
        user = self.request.user
        if user.is_meter_reader and not user.is_super_admin:
            qs = qs.filter(customer__assigned_reader=user)
        status = self.request.GET.get("status", "").strip()
        q = self.request.GET.get("q", "").strip()
        if status:
            qs = qs.filter(status=status)
        if q:
            qs = qs.filter(meter_number__icontains=q) | qs.filter(customer__customer_code__icontains=q)
        return qs


class WaterMeterCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = WaterMeter
    form_class = WaterMeterForm
    template_name = "meters/meter_form.html"
    success_url = reverse_lazy("meters:list")

    def form_valid(self, form):
        response = super().form_valid(form)
        log_action(
            self.request.user,
            "METER_CREATED",
            instance=self.object,
            details={"meter_number": self.object.meter_number, "customer": self.object.customer.customer_code},
            request=self.request,
        )
        messages.success(self.request, f"Meter {self.object.meter_number} registered.")
        return response


class WaterMeterDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.BILLING_OFFICER,
        User.Role.METER_READER,
        User.Role.PAYMENT_OFFICER,
    )
    model = WaterMeter
    template_name = "meters/meter_detail.html"
    context_object_name = "meter"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["readings"] = self.object.readings.select_related("billing_period", "submitted_by", "approved_by").order_by("-reading_date")
        ctx["replacements"] = self.object.replaced_by_records.select_related("new_meter", "recorded_by")
        return ctx


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def meter_replace_view(request, pk):
    old_meter = get_object_or_404(WaterMeter, pk=pk)
    if request.method == "POST":
        form = MeterReplacementForm(request.POST)
        if form.is_valid():
            try:
                replace_water_meter(
                    old_meter=old_meter,
                    new_meter_number=form.cleaned_data["new_meter_number"],
                    serial_number=form.cleaned_data["serial_number"],
                    replacement_date=form.cleaned_data["replacement_date"],
                    old_meter_final_reading=form.cleaned_data["old_meter_final_reading"],
                    new_meter_initial_reading=form.cleaned_data["new_meter_initial_reading"],
                    reason=form.cleaned_data["reason"],
                    recorded_by=request.user,
                    request=request,
                )
                messages.success(request, f"Meter {old_meter.meter_number} replaced and history preserved.")
                return redirect("meters:list")
            except ValidationError as exc:
                form.add_error(None, exc.message)
    else:
        form = MeterReplacementForm()
    return render(request, "meters/meter_replace.html", {"form": form, "old_meter": old_meter})


class MeterReadingListView(RoleRequiredMixin, ListView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.BILLING_OFFICER,
        User.Role.METER_READER,
    )
    model = MeterReading
    template_name = "meters/reading_list.html"
    context_object_name = "readings"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            "meter", "meter__customer", "billing_period", "submitted_by", "approved_by"
        )
        user = self.request.user
        if user.is_meter_reader and not user.is_super_admin:
            qs = qs.filter(submitted_by=user)
        status = self.request.GET.get("status", "").strip()
        if status:
            qs = qs.filter(status=status)
        if self.request.GET.get("suspicious") == "1":
            qs = qs.filter(is_suspicious=True)
        return qs


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER)
def submit_reading_view(request):
    if request.method == "POST":
        form = MeterReadingForm(request.POST, request.FILES)
        if form.is_valid():
            meter = form.cleaned_data["meter"]
            if request.user.is_meter_reader and not request.user.is_super_admin:
                if meter.customer.assigned_reader_id and meter.customer.assigned_reader_id != request.user.id:
                    raise PermissionDenied("You can only submit readings for your assigned customers.")
            try:
                reading = submit_meter_reading(
                    meter=meter,
                    billing_period=form.cleaned_data["billing_period"],
                    reading_date=form.cleaned_data["reading_date"],
                    current_reading=form.cleaned_data["current_reading"],
                    submitted_by=request.user,
                    remarks=form.cleaned_data["remarks"],
                    photo=form.cleaned_data.get("photo"),
                    is_reset_or_replacement=form.cleaned_data["is_reset_or_replacement"],
                    request=request,
                )
                messages.success(request, f"Reading submitted ({reading.consumption} m3).")
                if reading.is_suspicious:
                    messages.warning(request, f"Flagged as suspicious: {reading.suspicious_reason}")
                return redirect("meters:reading_list")
            except ValidationError as exc:
                form.add_error(None, exc.message)
    else:
        form = MeterReadingForm()
    return render(request, "meters/reading_form.html", {"form": form})


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER)
def approve_reading_view(request, pk):
    reading = get_object_or_404(MeterReading, pk=pk)
    if request.method == "POST":
        try:
            approve_meter_reading(reading=reading, approver=request.user, request=request)
            messages.success(request, f"Reading #{reading.pk} approved.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
    return redirect("meters:reading_list")


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER)
def reject_reading_view(request, pk):
    reading = get_object_or_404(MeterReading, pk=pk)
    if request.method == "POST":
        reason = request.POST.get("reason", "")
        try:
            reject_meter_reading(reading=reading, reviewer=request.user, reason=reason, request=request)
            messages.warning(request, f"Reading #{reading.pk} rejected.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
    return redirect("meters:reading_list")
