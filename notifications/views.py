from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.generic import ListView

from accounts.models import User
from accounts.permissions import RoleRequiredMixin, role_required
from customers.models import Customer
from .models import Notification
from .services import send_announcement


class NotificationListView(RoleRequiredMixin, ListView):
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)
    model = Notification
    template_name = "notifications/notification_list.html"
    context_object_name = "notifications"
    paginate_by = 30

    def get_queryset(self):
        return super().get_queryset().select_related("customer", "created_by")


@role_required(User.Role.SUPER_ADMIN)
def send_announcement_view(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        message = request.POST.get("message", "").strip()
        category = request.POST.get("category", "").strip()
        if title and message:
            count = send_announcement(
                title=title, message=message, actor=request.user, category=category, request=request
            )
            messages.success(request, f"Announcement queued for {count} customer(s).")
            return redirect("notifications:list")
        messages.error(request, "Title and message are required.")
    return render(
        request,
        "notifications/announcement_form.html",
        {"categories": Customer.Category.choices},
    )
