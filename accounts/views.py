from django.contrib import messages
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import ListView, UpdateView, CreateView

from audit.services import log_action
from .forms import StaffCreateForm, StaffLoginForm, StaffUpdateForm, SystemSettingForm
from .models import SystemSetting, User
from .permissions import RoleRequiredMixin, role_required


class StaffLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = StaffLoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        log_action(self.request.user, "LOGIN", instance=self.request.user, request=self.request)
        return response


class StaffLogoutView(LogoutView):
    next_page = reverse_lazy("accounts:login")


class StaffListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.SUPER_ADMIN,)
    model = User
    template_name = "accounts/staff_list.html"
    context_object_name = "staff_list"
    paginate_by = 25


class StaffCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = (User.Role.SUPER_ADMIN,)
    model = User
    form_class = StaffCreateForm
    template_name = "accounts/staff_form.html"
    success_url = reverse_lazy("accounts:staff_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        log_action(
            self.request.user,
            "STAFF_CREATED",
            instance=self.object,
            details={"username": self.object.username, "role": self.object.role},
            request=self.request,
        )
        messages.success(self.request, f"Staff user {self.object.username} created.")
        return response


class StaffUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = (User.Role.SUPER_ADMIN,)
    model = User
    form_class = StaffUpdateForm
    template_name = "accounts/staff_form.html"
    success_url = reverse_lazy("accounts:staff_list")

    def form_valid(self, form):
        old_role = self.get_object().role
        response = super().form_valid(form)
        log_action(
            self.request.user,
            "STAFF_UPDATED",
            instance=self.object,
            details={"old_role": old_role, "new_role": self.object.role, "is_active": self.object.is_active},
            request=self.request,
        )
        messages.success(self.request, f"Staff user {self.object.username} updated.")
        return response


@role_required(User.Role.SUPER_ADMIN)
def system_settings_view(request):
    setting = SystemSetting.get_solo()
    if request.method == "POST":
        form = SystemSettingForm(request.POST, instance=setting)
        if form.is_valid():
            form.save()
            log_action(
                request.user,
                "SYSTEM_SETTINGS_UPDATED",
                instance=setting,
                details={"office_name": setting.office_name},
                request=request,
            )
            messages.success(request, "System settings updated.")
            return redirect("accounts:settings")
    else:
        form = SystemSettingForm(instance=setting)
    return render(request, "accounts/settings.html", {"form": form, "setting": setting})
