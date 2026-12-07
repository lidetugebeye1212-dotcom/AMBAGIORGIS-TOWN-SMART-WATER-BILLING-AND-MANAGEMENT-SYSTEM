import React, { useEffect, useState } from "react";
import { Check, Plus, X } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function MetersPage() {
  const { user } = useAuth();
  const canManageMeters = user?.is_super_admin || user?.role === "BILLING_OFFICER";
  const [tab, setTab] = useState("meters");
  const [meters, setMeters] = useState([]);
  const [readings, setReadings] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [periods, setPeriods] = useState([]);
  const [meterForm, setMeterForm] = useState({ meter_number: "", customer: "", installation_date: "", initial_reading: "0.00" });
  const [readingForm, setReadingForm] = useState({ meter: "", billing_period: "", reading_date: "", current_reading: "", remarks: "" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadAll() {
    try {
      const [m, r, c, p] = await Promise.all([
        apiRequest("/meters/"),
        apiRequest("/readings/"),
        apiRequest("/customers/"),
        apiRequest("/periods/"),
      ]);
      setMeters(m.results || m);
      setReadings(r.results || r);
      setCustomers(c.results || c);
      setPeriods(p.results || p);
    } catch (e) {
      setErr(e.message);
    }
  }

  useEffect(() => { loadAll(); }, []);

  async function createMeter(e) {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      await apiRequest("/meters/", { method: "POST", body: JSON.stringify(meterForm) });
      setMsg("Water meter registered.");
      setMeterForm({ meter_number: "", customer: "", installation_date: "", initial_reading: "0.00" });
      loadAll();
    } catch (e2) { setErr(e2.message); }
  }

  async function submitReading(e) {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      const created = await apiRequest("/readings/", { method: "POST", body: JSON.stringify(readingForm) });
      setMsg(`Reading submitted (${created.consumption} m3).`);
      setReadingForm({ meter: "", billing_period: "", reading_date: "", current_reading: "", remarks: "" });
      loadAll();
    } catch (e2) { setErr(e2.message); }
  }

  async function approveReading(id) {
    setErr(""); setMsg("");
    try {
      await apiRequest(`/readings/${id}/approve/`, { method: "POST" });
      setMsg("Reading approved.");
      loadAll();
    } catch (e) { setErr(e.message); }
  }

  async function rejectReading(id) {
    const reason = window.prompt("Enter rejection reason:");
    if (!reason) return;
    try {
      await apiRequest(`/readings/${id}/reject/`, { method: "POST", body: JSON.stringify({ reason }) });
      setMsg("Reading rejected.");
      loadAll();
    } catch (e) { setErr(e.message); }
  }

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Water Meters & Readings</h1>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <button className={`btn ${tab === "meters" ? "btn-primary" : "btn-outline"}`} onClick={() => setTab("meters")}>Meters</button>
          <button className={`btn ${tab === "readings" ? "btn-primary" : "btn-outline"}`} onClick={() => setTab("readings")}>Meter Readings</button>
        </div>
      </div>

      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}

      {tab === "meters" ? (
        <>
          {canManageMeters && (
            <div className="card" style={{ marginBottom: "1rem" }}>
              <h3 style={{ marginTop: 0 }}>Register Meter</h3>
              <form onSubmit={createMeter}>
                <div className="form-grid">
                  <input className="input" placeholder="Meter Number" value={meterForm.meter_number} onChange={(e) => setMeterForm({ ...meterForm, meter_number: e.target.value })} required />
                  <select value={meterForm.customer} onChange={(e) => setMeterForm({ ...meterForm, customer: e.target.value })} required>
                    <option value="">Select Customer</option>
                    {customers.map((c) => <option key={c.id} value={c.id}>{c.customer_code} - {c.full_name}</option>)}
                  </select>
                  <input className="input" type="date" value={meterForm.installation_date} onChange={(e) => setMeterForm({ ...meterForm, installation_date: e.target.value })} required />
                  <input className="input" type="number" step="0.01" placeholder="Initial Reading" value={meterForm.initial_reading} onChange={(e) => setMeterForm({ ...meterForm, initial_reading: e.target.value })} required />
                </div>
                <button className="btn btn-primary"><Plus size={15} /> Register Meter</button>
              </form>
            </div>
          )}

          <div className="card table-wrap">
            <table>
              <thead><tr><th>Meter #</th><th>Customer</th><th>Installed</th><th>Initial Reading</th><th>Status</th></tr></thead>
              <tbody>
                {meters.map((m) => (
                  <tr key={m.id}>
                    <td><strong>{m.meter_number}</strong></td>
                    <td>{m.customer_code} - {m.customer_name}</td>
                    <td>{m.installation_date}</td>
                    <td>{m.initial_reading}</td>
                    <td><span className="badge">{m.status}</span></td>
                  </tr>
                ))}
                {!meters.length && <tr><td colSpan="5">No meters registered.</td></tr>}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <>
          <div className="card" style={{ marginBottom: "1rem" }}>
            <h3 style={{ marginTop: 0 }}>Submit Meter Reading</h3>
            <form onSubmit={submitReading}>
              <div className="form-grid">
                <select value={readingForm.meter} onChange={(e) => setReadingForm({ ...readingForm, meter: e.target.value })} required>
                  <option value="">Select Active Meter</option>
                  {meters.filter((m) => m.status === "ACTIVE").map((m) => <option key={m.id} value={m.id}>{m.meter_number} ({m.customer_code})</option>)}
                </select>
                <select value={readingForm.billing_period} onChange={(e) => setReadingForm({ ...readingForm, billing_period: e.target.value })} required>
                  <option value="">Select Billing Period</option>
                  {periods.map((p) => <option key={p.id} value={p.id}>{p.code} - {p.name}</option>)}
                </select>
                <input className="input" type="date" value={readingForm.reading_date} onChange={(e) => setReadingForm({ ...readingForm, reading_date: e.target.value })} required />
                <input className="input" type="number" step="0.01" placeholder="Current Reading" value={readingForm.current_reading} onChange={(e) => setReadingForm({ ...readingForm, current_reading: e.target.value })} required />
              </div>
              <button className="btn btn-primary">Submit Reading</button>
            </form>
          </div>

          <div className="card table-wrap">
            <table>
              <thead><tr><th>Meter</th><th>Customer</th><th>Period</th><th>Prev -&gt; Curr</th><th>Consumption</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {readings.map((r) => (
                  <tr key={r.id}>
                    <td>{r.meter_number}</td>
                    <td>{r.customer_code}</td>
                    <td>{r.period_code}</td>
                    <td>{r.previous_reading} -&gt; {r.current_reading}</td>
                    <td><strong>{r.consumption} m3</strong> {r.is_suspicious && <span className="badge badge-danger">Suspicious</span>}</td>
                    <td><span className={`badge ${r.status === "APPROVED" ? "badge-success" : r.status === "PENDING" ? "badge-warning" : "badge-danger"}`}>{r.status}</span></td>
                    <td style={{ display: "flex", gap: "0.35rem" }}>
                      {r.status === "PENDING" && user?.can_approve_readings && (
                        <>
                          <button className="btn btn-success btn-sm" onClick={() => approveReading(r.id)}><Check size={13} /> Approve</button>
                          <button className="btn btn-danger btn-sm" onClick={() => rejectReading(r.id)}><X size={13} /> Reject</button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
                {!readings.length && <tr><td colSpan="7">No readings yet.</td></tr>}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
