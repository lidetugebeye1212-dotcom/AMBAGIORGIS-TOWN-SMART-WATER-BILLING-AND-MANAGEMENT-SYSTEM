from django.views.generic import ListView
from accounts.models import User
from accounts.permissions import RoleRequiredMixin
from .models import AuditLog


class AuditLogListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.SUPER_ADMIN,)
    model = AuditLog
    template_name = "audit/audit_list.html"
    context_object_name = "logs"
    paginate_by = 50

    def get_queryset(self):
        qs = super().get_queryset().select_related("user")
        action = self.request.GET.get("action", "").strip()
        model_name = self.request.GET.get("model_name", "").strip()
        if action:
            qs = qs.filter(action__icontains=action)
        if model_name:
            qs = qs.filter(model_name__icontains=model_name)
        return qs
