import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function BillingPage() {
  const { user } = useAuth();
  const canBill = user?.is_super_admin || user?.role === "BILLING_OFFICER";
  const [tab, setTab] = useState("bills");
  const [bills, setBills] = useState([]);
  const [tariffs, setTariffs] = useState([]);
  const [periods, setPeriods] = useState([]);
  const [periodForm, setPeriodForm] = useState({ code: "", name: "", start_date: "", end_date: "", due_date: "" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadAll() {
    try {
      const [b, t, p] = await Promise.all([
        apiRequest("/bills/"),
        apiRequest("/tariffs/").catch(() => []),
        apiRequest("/periods/").catch(() => []),
      ]);
      setBills(b.results || b);
      setTariffs(t.results || t || []);
      setPeriods(p.results || p || []);
    } catch (e) { setErr(e.message); }
  }

  useEffect(() => { loadAll(); }, []);

  async function generateBills() {
    setErr(""); setMsg("");
    try {
      const res = await apiRequest("/bills/generate/", { method: "POST" });
      setMsg(`Generated ${res.generated} draft bill(s).`);
      loadAll();
    } catch (e) { setErr(e.message); }
  }

  async function issueBill(id) {
    setErr(""); setMsg("");
    try {
      await apiRequest(`/bills/${id}/issue/`, { method: "POST" });
      setMsg("Bill issued.");
      loadAll();
    } catch (e) { setErr(e.message); }
  }

  async function createPeriod(e) {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      await apiRequest("/periods/", { method: "POST", body: JSON.stringify(periodForm) });
      setMsg("Billing period created.");
      setPeriodForm({ code: "", name: "", start_date: "", end_date: "", due_date: "" });
      loadAll();
    } catch (e2) { setErr(e2.message); }
  }

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Tariffs & Billing</h1>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <button className={`btn ${tab === "bills" ? "btn-primary" : "btn-outline"}`} onClick={() => setTab("bills")}>Bills</button>
          <button className={`btn ${tab === "tariffs" ? "btn-primary" : "btn-outline"}`} onClick={() => setTab("tariffs")}>Tariffs</button>
          <button className={`btn ${tab === "periods" ? "btn-primary" : "btn-outline"}`} onClick={() => setTab("periods")}>Billing Periods</button>
          {canBill && tab === "bills" && <button className="btn btn-success" onClick={generateBills}>Generate Bills</button>}
        </div>
      </div>

      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}

      {tab === "bills" && (
        <div className="card table-wrap">
          <table>
            <thead><tr><th>Bill #</th><th>Customer</th><th>Period</th><th>Usage</th><th>Total</th><th>Paid</th><th>Balance</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              {bills.map((b) => (
                <tr key={b.id}>
                  <td><strong>{b.bill_number}</strong></td>
                  <td>{b.customer_code} - {b.customer_name}</td>
                  <td>{b.period_code}</td>
                  <td>{b.consumption} m3</td>
                  <td>{b.total_amount} ETB</td>
                  <td>{b.amount_paid}</td>
                  <td><strong>{b.outstanding_balance}</strong></td>
                  <td><span className={`badge ${b.status === "PAID" ? "badge-success" : b.status === "OVERDUE" ? "badge-danger" : "badge-info"}`}>{b.status}</span></td>
                  <td>
                    {canBill && b.status === "DRAFT" && (
                      <button className="btn btn-success btn-sm" onClick={() => issueBill(b.id)}>Issue</button>
                    )}
                  </td>
                </tr>
              ))}
              {!bills.length && <tr><td colSpan="9">No bills found.</td></tr>}
            </tbody>
          </table>
        </div>
      )}

      {tab === "tariffs" && (
        <div className="card table-wrap">
          <table>
            <thead><tr><th>Name</th><th>Category</th><th>Fixed Charge</th><th>Effective</th><th>Slabs</th></tr></thead>
            <tbody>
              {tariffs.map((t) => (
                <tr key={t.id}>
                  <td><strong>{t.name}</strong></td>
                  <td>{t.category}</td>
                  <td>{t.fixed_charge} ETB</td>
                  <td>{t.effective_from} to {t.effective_to || "Ongoing"}</td>
                  <td>{(t.slabs || []).map((s) => `${s.min_units}-${s.max_units ?? "∞"} m3 @ ${s.rate_per_unit}`).join(" | ")}</td>
                </tr>
              ))}
              {!tariffs.length && <tr><td colSpan="5">No tariffs configured.</td></tr>}
            </tbody>
          </table>
        </div>
      )}

      {tab === "periods" && (
        <>
          {canBill && (
            <div className="card" style={{ marginBottom: "1rem" }}>
              <h3 style={{ marginTop: 0 }}>New Billing Period</h3>
              <form onSubmit={createPeriod}>
                <div className="form-grid">
                  <input className="input" placeholder="Code (e.g. 2026-12)" value={periodForm.code} onChange={(e) => setPeriodForm({ ...periodForm, code: e.target.value })} required />
                  <input className="input" placeholder="Name (e.g. December 2026)" value={periodForm.name} onChange={(e) => setPeriodForm({ ...periodForm, name: e.target.value })} required />
                  <input className="input" type="date" value={periodForm.start_date} onChange={(e) => setPeriodForm({ ...periodForm, start_date: e.target.value })} required />
                  <input className="input" type="date" value={periodForm.end_date} onChange={(e) => setPeriodForm({ ...periodForm, end_date: e.target.value })} required />
                  <input className="input" type="date" value={periodForm.due_date} onChange={(e) => setPeriodForm({ ...periodForm, due_date: e.target.value })} required />
                </div>
                <button className="btn btn-primary">Create Period</button>
              </form>
            </div>
          )}
          <div className="card table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Name</th><th>Start</th><th>End</th><th>Due Date</th><th>Closed</th></tr></thead>
              <tbody>
                {periods.map((p) => (
                  <tr key={p.id}><td>{p.code}</td><td>{p.name}</td><td>{p.start_date}</td><td>{p.end_date}</td><td>{p.due_date}</td><td>{p.is_closed ? "Yes" : "No"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
