import React, { useEffect, useState } from "react";
import { KeyRound, Plus, UserCheck, UserX } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function CustomersPage() {
  const { user } = useAuth();
  const canEdit = user?.is_super_admin || user?.role === "BILLING_OFFICER";
  const [customers, setCustomers] = useState([]);
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ full_name: "", phone_number: "", address: "", kebele: "", category: "RESIDENTIAL" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function load() {
    try {
      const params = new URLSearchParams();
      if (q) params.set("q", q);
      if (category) params.set("category", category);
      const res = await apiRequest(`/customers/?${params.toString()}`);
      setCustomers(res.results || res);
    } catch (e) {
      setErr(e.message);
    }
  }

  useEffect(() => { load(); }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setErr("");
    setMsg("");
    try {
      await apiRequest("/customers/", { method: "POST", body: JSON.stringify(form) });
      setForm({ full_name: "", phone_number: "", address: "", kebele: "", category: "RESIDENTIAL" });
      setShowForm(false);
      setMsg("Customer created successfully.");
      load();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  async function handleOtp(id) {
    setErr("");
    try {
      const res = await apiRequest(`/customers/${id}/telegram-otp/`, { method: "POST" });
      setMsg(`Telegram Linking OTP for ${res.customer_code}: ${res.otp}`);
    } catch (e) {
      setErr(e.message);
    }
  }

  async function handleDeactivate(id) {
    setErr("");
    try {
      await apiRequest(`/customers/${id}/deactivate/`, { method: "POST" });
      setMsg("Customer deactivated (historical records preserved).");
      load();
    } catch (e) {
      setErr(e.message);
    }
  }
  async function handleReactivate(id) {
    setErr("");
    try {
      await apiRequest(`/customers/${id}/reactivate/`, { method: "POST" });
      setMsg("Customer reactivated.");
      load();
    } catch (e) {
      setErr(e.message);
    }
  }
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Customers</h1>
        {canEdit && (
          <button className="btn btn-primary" onClick={() => setShowForm(!showForm)}>
            <Plus size={16} /> Add Customer
          </button>
        )}
      </div>

      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}

      {showForm && (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <h3 style={{ marginTop: 0 }}>New Customer</h3>
          <form onSubmit={handleCreate}>
            <div className="form-grid">
              <input className="input" placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
              <input className="input" placeholder="Phone Number" value={form.phone_number} onChange={(e) => setForm({ ...form, phone_number: e.target.value })} required />
              <input className="input" placeholder="Address" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} required />
              <input className="input" placeholder="Kebele" value={form.kebele} onChange={(e) => setForm({ ...form, kebele: e.target.value })} />
              <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="RESIDENTIAL">Residential</option>
                <option value="COMMERCIAL">Commercial</option>
                <option value="INSTITUTIONAL">Institutional</option>
              </select>
            </div>
            <button className="btn btn-primary">Save Customer</button>
          </form>
        </div>
      )}

      <div className="card" style={{ marginBottom: "1rem" }}>
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <input className="input" style={{ maxWidth: 260 }} placeholder="Search code, name, phone..." value={q} onChange={(e) => setQ(e.target.value)} />
          <select style={{ maxWidth: 180 }} value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All Categories</option>
            <option value="RESIDENTIAL">Residential</option>
            <option value="COMMERCIAL">Commercial</option>
            <option value="INSTITUTIONAL">Institutional</option>
          </select>
          <button className="btn btn-outline" onClick={load}>Filter</button>
        </div>
      </div>

      <div className="card table-wrap">
        <table>
          <thead><tr><th>Code</th><th>Full Name</th><th>Phone</th><th>Category</th><th>Status</th><th>Telegram</th><th>Actions</th></tr></thead>
          <tbody>
            {customers.map((c) => (
              <tr key={c.id}>
                <td><strong>{c.customer_code}</strong></td>
                <td>{c.full_name}</td>
                <td>{c.phone_number}</td>
                <td>{c.category_display}</td>
                <td><span className={`badge ${c.status === "ACTIVE" ? "badge-success" : ""}`}>{c.status_display}</span></td>
                <td>{c.is_telegram_linked ? <span className="badge badge-info">Linked</span> : "Not linked"}</td>
                <td style={{ display: "flex", gap: "0.35rem" }}>
                  {canEdit && (
                    <>
                      <button className="btn btn-outline btn-sm" onClick={() => handleOtp(c.id)} title="Generate Telegram OTP"><KeyRound size={13} /> OTP</button>
                     {c.status === "ACTIVE" ? (
  <button className="btn btn-danger btn-sm" onClick={() => handleDeactivate(c.id)} title="Deactivate"><UserX size={13} /></button>
) : (
  <button className="btn btn-success btn-sm" onClick={() => handleReactivate(c.id)} title="Reactivate"><UserCheck size={13} /> Reactivate</button>
)}
                    </>
                  )}
                </td>
              </tr>
            ))}
            {!customers.length && <tr><td colSpan="7">No customers found.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
