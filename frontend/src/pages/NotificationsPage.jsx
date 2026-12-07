import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function NotificationsPage() {
  const { user } = useAuth();
  const [items, setItems] = useState([]);
  const [form, setForm] = useState({ title: "", message: "", category: "" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function load() {
    try {
      const res = await apiRequest("/notifications/");
      setItems(res.results || res);
    } catch (e) { setErr(e.message); }
  }

  useEffect(() => { load(); }, []);

  async function sendAnnouncement(e) {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      const res = await apiRequest("/notifications/announce/", { method: "POST", body: JSON.stringify(form) });
      setMsg(`Announcement queued for ${res.queued} customer(s).`);
      setForm({ title: "", message: "", category: "" });
      load();
    } catch (e2) { setErr(e2.message); }
  }

  return (
    <div>
      <div className="page-header"><h1 className="page-title">Notifications & Announcements</h1></div>
      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}

      {user?.is_super_admin && (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <h3 style={{ marginTop: 0 }}>Send Water Office Announcement</h3>
          <form onSubmit={sendAnnouncement}>
            <div className="form-grid">
              <input className="input" placeholder="Announcement Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
              <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="">All Active Customers</option>
                <option value="RESIDENTIAL">Residential</option>
                <option value="COMMERCIAL">Commercial</option>
                <option value="INSTITUTIONAL">Institutional</option>
              </select>
            </div>
            <textarea className="input" rows="3" placeholder="Message..." value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} required style={{ marginBottom: "0.75rem" }} />
            <button className="btn btn-primary">Send Announcement</button>
          </form>
        </div>
      )}

      <div className="card table-wrap">
        <table>
          <thead><tr><th>Type</th><th>Customer</th><th>Title</th><th>Status</th><th>Created</th></tr></thead>
          <tbody>
            {items.map((n) => (
              <tr key={n.id}>
                <td>{n.notification_type}</td>
                <td>{n.customer_code || "-"}</td>
                <td>{n.title}</td>
                <td><span className="badge">{n.status}</span></td>
                <td>{n.created_at}</td>
              </tr>
            ))}
            {!items.length && <tr><td colSpan="5">No notifications yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
