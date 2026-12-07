import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function PaymentsPage() {
  const { user } = useAuth();
  const canPay = user?.is_super_admin || user?.role === "PAYMENT_OFFICER";
  const [txs, setTxs] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [bills, setBills] = useState([]);
  const [form, setForm] = useState({ customer: "", bank_name: "", transaction_reference: "", amount: "", transaction_date: "" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadAll() {
    try {
      const [p, c, b] = await Promise.all([apiRequest("/payments/"), apiRequest("/customers/"), apiRequest("/bills/")]);
      setTxs(p.results || p);
      setCustomers(c.results || c);
      setBills(b.results || b);
    } catch (e) { setErr(e.message); }
  }

  useEffect(() => { loadAll(); }, []);

  async function recordTx(e) {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      await apiRequest("/payments/", { method: "POST", body: JSON.stringify(form) });
      setMsg("Bank transaction recorded (Pending verification).");
      setForm({ customer: "", bank_name: "", transaction_reference: "", amount: "", transaction_date: "" });
      loadAll();
    } catch (e2) { setErr(e2.message); }
  }

  async function txAction(id, action, body = null) {
    setErr(""); setMsg("");
    try {
      await apiRequest(`/payments/${id}/${action}/`, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      });
      setMsg(`Transaction ${action} completed.`);
      loadAll();
    } catch (e) { setErr(e.message); }
  }

  async function allocateOldest(tx) {
    const unpaid = bills.find((b) => b.customer === tx.customer && ["ISSUED", "PARTIALLY_PAID", "OVERDUE"].includes(b.status));
    if (!unpaid) {
      setErr("No unpaid bills found for this customer.");
      return;
    }
    const maxAlloc = Math.min(parseFloat(tx.unallocated_amount), parseFloat(unpaid.outstanding_balance)).toFixed(2);
    await txAction(tx.id, "allocate", { bill_id: unpaid.id, amount: maxAlloc });
  }

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Bank Payments & Reconciliation</h1>
      </div>

      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}

      {canPay && (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <h3 style={{ marginTop: 0 }}>Record Bank Transaction</h3>
          <form onSubmit={recordTx}>
            <div className="form-grid">
              <select value={form.customer} onChange={(e) => setForm({ ...form, customer: e.target.value })} required>
                <option value="">Select Customer</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.customer_code} - {c.full_name}</option>)}
              </select>
              <input className="input" placeholder="Bank Name (e.g. CBE)" value={form.bank_name} onChange={(e) => setForm({ ...form, bank_name: e.target.value })} required />
              <input className="input" placeholder="Transaction Reference" value={form.transaction_reference} onChange={(e) => setForm({ ...form, transaction_reference: e.target.value })} required />
              <input className="input" type="number" step="0.01" placeholder="Amount (ETB)" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} required />
              <input className="input" type="date" value={form.transaction_date} onChange={(e) => setForm({ ...form, transaction_date: e.target.value })} required />
            </div>
            <button className="btn btn-primary">Record Transaction</button>
          </form>
        </div>
      )}

      <div className="card table-wrap">
        <table>
          <thead><tr><th>Reference</th><th>Customer</th><th>Bank</th><th>Amount</th><th>Unallocated</th><th>Date</th><th>Status</th><th>Reconciled</th><th>Actions</th></tr></thead>
          <tbody>
            {txs.map((tx) => (
              <tr key={tx.id}>
                <td><strong>{tx.transaction_reference}</strong></td>
                <td>{tx.customer_code} - {tx.customer_name}</td>
                <td>{tx.bank_name}</td>
                <td>{tx.amount} ETB</td>
                <td>{tx.unallocated_amount}</td>
                <td>{tx.transaction_date}</td>
                <td><span className={`badge ${tx.status === "VERIFIED" ? "badge-success" : tx.status === "PENDING" ? "badge-warning" : "badge-danger"}`}>{tx.status}</span></td>
                <td>{tx.reconciled ? "Yes" : "No"}</td>
                <td style={{ display: "flex", gap: "0.3rem", flexWrap: "wrap" }}>
                  {canPay && tx.status === "PENDING" && (
                    <button className="btn btn-success btn-sm" onClick={() => txAction(tx.id, "verify")}>Verify</button>
                  )}
                  {canPay && tx.status === "VERIFIED" && parseFloat(tx.unallocated_amount) > 0 && (
                    <button className="btn btn-primary btn-sm" onClick={() => allocateOldest(tx)}>Allocate to Bill</button>
                  )}
                  {canPay && tx.status === "VERIFIED" && !tx.reconciled && (
                    <button className="btn btn-outline btn-sm" onClick={() => txAction(tx.id, "reconcile")}>Reconcile</button>
                  )}
                </td>
              </tr>
            ))}
            {!txs.length && <tr><td colSpan="9">No bank transactions yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
