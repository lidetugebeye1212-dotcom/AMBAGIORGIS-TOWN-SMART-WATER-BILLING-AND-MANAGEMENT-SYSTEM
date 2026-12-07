from decimal import Decimal
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from accounts.models import User
from accounts.permissions import RoleRequiredMixin, role_required
from audit.services import log_action
from meters.models import MeterReading
from .forms import BillingPeriodForm, TariffForm, TariffSlabForm
from .models import Bill, BillingPeriod, Tariff, TariffSlab
from .services import adjust_bill, cancel_bill, generate_bill_from_reading, issue_bill


class BillingPeriodListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = BillingPeriod
    template_name = "billing/period_list.html"
    context_object_name = "periods"
    paginate_by = 25


class BillingPeriodCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = BillingPeriod
    form_class = BillingPeriodForm
    template_name = "billing/period_form.html"
    success_url = reverse_lazy("billing:period_list")


class TariffListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = Tariff
    template_name = "billing/tariff_list.html"
    context_object_name = "tariffs"
    paginate_by = 25


class TariffCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = Tariff
    form_class = TariffForm
    template_name = "billing/tariff_form.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.can_manage_tariffs():
            raise PermissionDenied("You are not authorized to create or modify tariffs.")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        log_action(self.request.user, "TARIFF_CREATED", instance=self.object, details={"name": self.object.name}, request=self.request)
        messages.success(self.request, f"Tariff '{self.object.name}' created. Add progressive slabs below.")
        return response

    def get_success_url(self):
        return reverse_lazy("billing:tariff_detail", kwargs={"pk": self.object.pk})


class TariffDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = Tariff
    template_name = "billing/tariff_detail.html"
    context_object_name = "tariff"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["slabs"] = self.object.slabs.order_by("order", "min_units")
        ctx["slab_form"] = TariffSlabForm()
        return ctx


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def add_tariff_slab_view(request, pk):
    if not request.user.can_manage_tariffs():
        raise PermissionDenied("You are not authorized to modify tariffs.")
    tariff = get_object_or_404(Tariff, pk=pk)
    if request.method == "POST":
        form = TariffSlabForm(request.POST)
        if form.is_valid():
            slab = form.save(commit=False)
            slab.tariff = tariff
            try:
                slab.full_clean()
                slab.save()
                log_action(request.user, "TARIFF_SLAB_ADDED", instance=slab, details={"tariff": tariff.name}, request=request)
                messages.success(request, "Tariff slab added.")
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
    return redirect("billing:tariff_detail", pk=tariff.pk)


class BillListView(RoleRequiredMixin, ListView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.BILLING_OFFICER,
        User.Role.PAYMENT_OFFICER,
    )
    model = Bill
    template_name = "billing/bill_list.html"
    context_object_name = "bills"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("customer", "meter", "billing_period")
        status = self.request.GET.get("status", "").strip()
        q = self.request.GET.get("q", "").strip()
        if status:
            qs = qs.filter(status=status)
        if q:
            qs = qs.filter(
                Q(bill_number__icontains=q)
                | Q(customer__customer_code__icontains=q)
                | Q(customer__full_name__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = Bill.Status.choices
        ctx["unbilled_approved_count"] = MeterReading.objects.filter(
            status=MeterReading.Status.APPROVED, bill__isnull=True
        ).count()
        return ctx


class BillDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.BILLING_OFFICER,
        User.Role.PAYMENT_OFFICER,
    )
    model = Bill
    template_name = "billing/bill_detail.html"
    context_object_name = "bill"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["items"] = self.object.items.all()
        ctx["allocations"] = self.object.payment_allocations.select_related("transaction").order_by("-allocated_at")
        return ctx


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def generate_bills_view(request):
    approved_readings = MeterReading.objects.filter(
        status=MeterReading.Status.APPROVED, bill__isnull=True
    ).select_related("meter", "meter__customer", "billing_period")
    if request.method == "POST":
        created = 0
        errors = 0
        for reading in approved_readings:
            try:
                generate_bill_from_reading(reading=reading, created_by=request.user, request=request)
                created += 1
            except (ValidationError, PermissionDenied) as exc:
                errors += 1
                messages.warning(request, f"Reading #{reading.pk}: {exc}")
        if created:
            messages.success(request, f"Generated {created} draft bill(s).")
        elif not errors:
            messages.info(request, "No approved unbilled readings found.")
        return redirect("billing:bill_list")
    return render(request, "billing/generate_bills.html", {"readings": approved_readings})


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def issue_bill_view(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    if request.method == "POST":
        try:
            issue_bill(bill=bill, issuer=request.user, request=request)
            messages.success(request, f"Bill {bill.bill_number} issued.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
    return redirect("billing:bill_detail", pk=bill.pk)


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def cancel_bill_view(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    if request.method == "POST":
        reason = request.POST.get("reason", "")
        try:
            cancel_bill(bill=bill, reason=reason, actor=request.user, request=request)
            messages.warning(request, f"Bill {bill.bill_number} cancelled.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
    return redirect("billing:bill_detail", pk=bill.pk)


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def adjust_bill_view(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    if request.method == "POST":
        try:
            amount = Decimal(request.POST.get("adjustment_amount", "0"))
            reason = request.POST.get("reason", "")
            adjust_bill(bill=bill, adjustment_amount=amount, reason=reason, actor=request.user, request=request)
            messages.success(request, f"Bill {bill.bill_number} adjusted.")
        except Exception as exc:
            messages.error(request, str(exc))
    return redirect("billing:bill_detail", pk=bill.pk)
