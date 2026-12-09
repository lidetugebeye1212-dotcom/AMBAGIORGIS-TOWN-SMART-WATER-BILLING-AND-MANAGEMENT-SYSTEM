from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from accounts.models import User
from accounts.permissions import RoleRequiredMixin, role_required
from audit.services import log_action
from telegram_bot.services import generate_linking_otp
from .forms import CustomerForm
from .models import Customer


class CustomerListView(RoleRequiredMixin, ListView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.BILLING_OFFICER,
        User.Role.METER_READER,
        User.Role.PAYMENT_OFFICER,
    )
    model = Customer
    template_name = "customers/customer_list.html"
    context_object_name = "customers"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("assigned_reader")
        user = self.request.user
        if user.is_meter_reader and not user.is_super_admin:
            qs = qs.filter(assigned_reader=user)

        q = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "").strip()
        status = self.request.GET.get("status", "").strip()

        if q:
            qs = qs.filter(
                Q(customer_code__icontains=q)
                | Q(full_name__icontains=q)
                | Q(phone_number__icontains=q)
                | Q(address__icontains=q)
            )
        if category:
            qs = qs.filter(category=category)
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["categories"] = Customer.Category.choices
        ctx["statuses"] = Customer.Status.choices
        return ctx


class CustomerCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = Customer
    form_class = CustomerForm
    template_name = "customers/customer_form.html"
    success_url = reverse_lazy("customers:list")

    def form_valid(self, form):
        response = super().form_valid(form)
        log_action(
            self.request.user,
            "CUSTOMER_CREATED",
            instance=self.object,
            details={"customer_code": self.object.customer_code, "category": self.object.category},
            request=self.request,
        )
        messages.success(self.request, f"Customer {self.object.customer_code} created.")
        return response


class CustomerUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = Customer
    form_class = CustomerForm
    template_name = "customers/customer_form.html"

    def get_success_url(self):
        return reverse_lazy("customers:detail", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        log_action(
            self.request.user,
            "CUSTOMER_UPDATED",
            instance=self.object,
            details={"customer_code": self.object.customer_code, "status": self.object.status},
            request=self.request,
        )
        messages.success(self.request, f"Customer {self.object.customer_code} updated.")
        return response


class CustomerDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.BILLING_OFFICER,
        User.Role.METER_READER,
        User.Role.PAYMENT_OFFICER,
    )
    model = Customer
    template_name = "customers/customer_detail.html"
    context_object_name = "customer"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_meter_reader and not user.is_super_admin:
            qs = qs.filter(assigned_reader=user)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        c = self.object
        ctx["meters"] = c.meters.all()
        ctx["bills"] = c.bills.select_related("billing_period", "meter").order_by("-created_at")[:20]
        ctx["transactions"] = c.bank_transactions.order_by("-transaction_date", "-id")[:20]
        ctx["complaints"] = c.complaints.order_by("-created_at")[:10]
        return ctx


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def customer_deactivate_view(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    if request.method == "POST":
        customer.status = Customer.Status.INACTIVE
        customer.save(update_fields=["status", "updated_at"])
        log_action(
            request.user,
            "CUSTOMER_DEACTIVATED",
            instance=customer,
            details={"customer_code": customer.customer_code},
            request=request,
        )
        messages.warning(request, f"Customer {customer.customer_code} deactivated (records preserved).")
    return redirect("customers:detail", pk=customer.pk)


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def generate_telegram_otp_view(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    if request.method == "POST":
        code = generate_linking_otp(customer=customer, actor=request.user, request=request)
        messages.info(
            request,
            f"Telegram Linking OTP for {customer.customer_code}: {code} (share securely with the customer).",
        )
    return redirect("customers:detail", pk=customer.pk)
@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
def customer_reactivate_view(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    if request.method == "POST":
        if customer.status == Customer.Status.ACTIVE:
            messages.info(request, f"Customer {customer.customer_code} is already active.")
        else:
            old_status = customer.status
            customer.status = Customer.Status.ACTIVE
            customer.save(update_fields=["status", "updated_at"])
            log_action(
                request.user,
                "CUSTOMER_REACTIVATED",
                instance=customer,
                details={"customer_code": customer.customer_code, "old_status": old_status},
                request=request,
            )
            messages.success(request, f"Customer {customer.customer_code} reactivated.")
    return redirect("customers:detail", pk=customer.pk)