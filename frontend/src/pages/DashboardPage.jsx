import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { apiRequest } from "../api/client";

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest("/dashboard/").then(setData).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="alert alert-error">{error}</div>;
  if (!data) return <p>Loading dashboard...</p>;

  const k = data.kpis;
  const kpiCards = [
    { label: "Active Customers", value: k.total_customers },
    { label: "Active Meters", value: k.active_meters },
    { label: "Pending Readings", value: k.pending_readings },
    { label: "Bills Issued", value: k.bills_issued },
    { label: "Total Billed (ETB)", value: k.total_billed },
    { label: "Verified Payments (ETB)", value: k.total_verified_payments },
    { label: "Outstanding Balances (ETB)", value: k.outstanding_balances },
    { label: "Overdue Bills / Complaints", value: `${k.overdue_bills} / ${k.pending_complaints}` },
  ];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">{data.office_name}</h1>
          <span style={{ color: "#64748b", fontSize: "0.85rem" }}>Operational & Financial Overview</span>
        </div>
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <a className="btn btn-outline btn-sm" href="/reports/export/csv/outstanding/"><Download size={14} /> CSV: Outstanding</a>
          <a className="btn btn-outline btn-sm" href="/reports/export/csv/payments/"><Download size={14} /> CSV: Payments</a>
        </div>
      </div>

      <div className="kpi-grid">
        {kpiCards.map((c) => (
          <div className="card" key={c.label}>
            <div className="kpi-label">{c.label}</div>
            <div className="kpi-value">{c.value}</div>
          </div>
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: "1rem" }}>
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Recent Bills</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Bill #</th><th>Customer</th><th>Total</th><th>Balance</th><th>Status</th></tr></thead>
              <tbody>
                {data.recent_bills.map((b) => (
                  <tr key={b.id}>
                    <td>{b.bill_number}</td>
                    <td>{b.customer_code}</td>
                    <td>{b.total_amount}</td>
                    <td>{b.outstanding_balance}</td>
                    <td><span className="badge">{b.status}</span></td>
                  </tr>
                ))}
                {!data.recent_bills.length && <tr><td colSpan="5">No bills yet.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Recent Bank Transactions</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Reference</th><th>Customer</th><th>Bank</th><th>Amount</th><th>Status</th></tr></thead>
              <tbody>
                {data.recent_transactions.map((tx) => (
                  <tr key={tx.id}>
                    <td>{tx.transaction_reference}</td>
                    <td>{tx.customer_code}</td>
                    <td>{tx.bank_name}</td>
                    <td>{tx.amount}</td>
                    <td><span className="badge badge-info">{tx.status}</span></td>
                  </tr>
                ))}
                {!data.recent_transactions.length && <tr><td colSpan="5">No transactions yet.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
