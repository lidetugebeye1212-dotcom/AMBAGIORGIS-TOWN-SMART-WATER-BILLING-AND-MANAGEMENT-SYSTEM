import csv
from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.models import SystemSetting, User
from accounts.permissions import role_required
from billing.models import Bill
from complaints.models import Complaint
from customers.models import Customer
from meters.models import MeterReading, WaterMeter
from payments.models import BankTransaction


@login_required
def dashboard_overview_view(request):
    """Main role-aware administration dashboard overview."""
    active_bills = Bill.objects.exclude(status=Bill.Status.CANCELLED)
    issued_bills = active_bills.exclude(status=Bill.Status.DRAFT)

    total_billed = issued_bills.aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
    total_outstanding = issued_bills.aggregate(total=Sum("outstanding_balance"))["total"] or Decimal("0.00")
    total_verified_payments = (
        BankTransaction.objects.filter(status=BankTransaction.Status.VERIFIED).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    context = {
        "office_name": SystemSetting.get_solo().office_name,
        "total_customers": Customer.objects.filter(status=Customer.Status.ACTIVE).count(),
        "active_meters": WaterMeter.objects.filter(status=WaterMeter.Status.ACTIVE).count(),
        "pending_readings": MeterReading.objects.filter(status=MeterReading.Status.PENDING).count(),
        "bills_issued": issued_bills.count(),
        "total_billed": total_billed,
        "total_verified_payments": total_verified_payments,
        "outstanding_balances": total_outstanding,
        "overdue_bills": Bill.objects.filter(status=Bill.Status.OVERDUE).count(),
        "pending_complaints": Complaint.objects.filter(
            status__in=[Complaint.Status.SUBMITTED, Complaint.Status.ASSIGNED, Complaint.Status.IN_PROGRESS]
        ).count(),
        "recent_bills": active_bills.select_related("customer", "billing_period").order_by("-created_at")[:8],
        "recent_transactions": BankTransaction.objects.select_related("customer").order_by("-transaction_date", "-id")[:8],
    }
    return render(request, "dashboard/overview.html", context)


@role_required(
    User.Role.SUPER_ADMIN,
    User.Role.BILLING_OFFICER,
    User.Role.PAYMENT_OFFICER,
    User.Role.METER_READER,
)
def reports_index_view(request):
    """Operational & financial reports powered by live database records."""
    today = timezone.localdate()
    daily_collection = (
        BankTransaction.objects.filter(
            status=BankTransaction.Status.VERIFIED, transaction_date=today
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    monthly_collection = (
        BankTransaction.objects.filter(
            status=BankTransaction.Status.VERIFIED,
            transaction_date__year=today.year,
            transaction_date__month=today.month,
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    outstanding_bills = (
        Bill.objects.filter(
            status__in=[Bill.Status.ISSUED, Bill.Status.PARTIALLY_PAID, Bill.Status.OVERDUE]
        )
        .select_related("customer", "billing_period")
        .order_by("due_date")[:50]
    )
    overdue_bills = (
        Bill.objects.filter(status=Bill.Status.OVERDUE)
        .select_related("customer", "billing_period")
        .order_by("due_date")[:50]
    )
    unreconciled_txs = (
        BankTransaction.objects.filter(
            status=BankTransaction.Status.VERIFIED, reconciled=False
        )
        .select_related("customer")
        .order_by("transaction_date")[:50]
    )
    return render(
        request,
        "dashboard/reports.html",
        {
            "today": today,
            "daily_collection": daily_collection,
            "monthly_collection": monthly_collection,
            "outstanding_bills": outstanding_bills,
            "overdue_bills": overdue_bills,
            "unreconciled_txs": unreconciled_txs,
        },
    )


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.PAYMENT_OFFICER)
def export_report_csv_view(request, report_type: str):
    """Export actual database reports to CSV."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{report_type}_report.csv"'
    writer = csv.writer(response)

    if report_type == "outstanding":
        writer.writerow(["Bill Number", "Customer Code", "Customer Name", "Period", "Total (ETB)", "Paid (ETB)", "Outstanding (ETB)", "Due Date", "Status"])
        for b in Bill.objects.filter(
            status__in=[Bill.Status.ISSUED, Bill.Status.PARTIALLY_PAID, Bill.Status.OVERDUE]
        ).select_related("customer", "billing_period"):
            writer.writerow([
                b.bill_number, b.customer.customer_code, b.customer.full_name,
                b.billing_period.code, b.total_amount, b.amount_paid,
                b.outstanding_balance, b.due_date, b.status,
            ])
    elif report_type == "payments":
        writer.writerow(["Reference", "Customer Code", "Bank", "Amount (ETB)", "Allocated (ETB)", "Date", "Status", "Reconciled"])
        for tx in BankTransaction.objects.select_related("customer"):
            writer.writerow([
                tx.transaction_reference, tx.customer.customer_code, tx.bank_name,
                tx.amount, tx.allocated_amount, tx.transaction_date, tx.status, tx.reconciled,
            ])
    elif report_type == "readings":
        writer.writerow(["Meter", "Customer Code", "Period", "Date", "Previous", "Current", "Consumption (m3)", "Status", "Suspicious"])
        for r in MeterReading.objects.select_related("meter", "meter__customer", "billing_period"):
            writer.writerow([
                r.meter.meter_number, r.meter.customer.customer_code, r.billing_period.code,
                r.reading_date, r.previous_reading, r.current_reading, r.consumption,
                r.status, r.is_suspicious,
            ])
    elif report_type == "complaints":
        writer.writerow(["Complaint #", "Customer Code", "Category", "Status", "Assigned To", "Created At"])
        for c in Complaint.objects.select_related("customer", "assigned_to"):
            writer.writerow([
                c.complaint_number, c.customer.customer_code, c.category, c.status,
                c.assigned_to.username if c.assigned_to else "", c.created_at,
            ])
    else:
        writer.writerow(["Error"])
        writer.writerow([f"Unknown report type: {report_type}"])
    return response


@role_required(User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.PAYMENT_OFFICER)
def export_outstanding_pdf_view(request):
    """Export Outstanding Balances report as PDF using ReportLab."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        return HttpResponse(
            "PDF export requires reportlab. Install requirements.txt or use CSV export.",
            status=501,
            content_type="text/plain",
        )

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="outstanding_balances.pdf"'
    p = canvas.Canvas(response, pagesize=A4)
    y = 800
    p.setFont("Helvetica-Bold", 14)
    p.drawString(40, y, "Ambagiorgis Town Water Office - Outstanding Balances")
    y -= 25
    p.setFont("Helvetica", 9)
    for b in Bill.objects.filter(
        status__in=[Bill.Status.ISSUED, Bill.Status.PARTIALLY_PAID, Bill.Status.OVERDUE]
    ).select_related("customer", "billing_period")[:40]:
        line = f"{b.bill_number} | {b.customer.customer_code} | {b.customer.full_name[:22]} | Due: {b.due_date} | Bal: {b.outstanding_balance} ETB"
        p.drawString(40, y, line)
        y -= 16
        if y < 50:
            p.showPage()
            y = 800
            p.setFont("Helvetica", 9)
    p.save()
    return response
