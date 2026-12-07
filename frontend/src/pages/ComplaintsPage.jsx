import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";

export default function ComplaintsPage() {
  const [items, setItems] = useState([]);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function load() {
    try {
      const res = await apiRequest("/complaints/");
      setItems(res.results || res);
    } catch (e) { setErr(e.message); }
  }

  useEffect(() => { load(); }, []);

  async function resolveComplaint(c) {
    const notes = window.prompt("Resolution notes:", c.resolution_notes || "Resolved by office staff");
    if (notes === null) return;
    try {
      await apiRequest(`/complaints/${c.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ status: "RESOLVED", resolution_notes: notes }),
      });
      setMsg(`Complaint ${c.complaint_number} resolved.`);
      load();
    } catch (e) { setErr(e.message); }
  }

  return (
    <div>
      <div className="page-header"><h1 className="page-title">Customer Complaints</h1></div>
      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}
      <div className="card table-wrap">
        <table>
          <thead><tr><th>Number</th><th>Customer</th><th>Category</th><th>Description</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            {items.map((c) => (
              <tr key={c.id}>
                <td><strong>{c.complaint_number}</strong></td>
                <td>{c.customer_code} - {c.customer_name}</td>
                <td>{c.category}</td>
                <td>{c.description}</td>
                <td><span className={`badge ${c.status === "RESOLVED" ? "badge-success" : "badge-warning"}`}>{c.status}</span></td>
                <td>
                  {c.status !== "RESOLVED" && (
                    <button className="btn btn-success btn-sm" onClick={() => resolveComplaint(c)}>Resolve</button>
                  )}
                </td>
              </tr>
            ))}
            {!items.length && <tr><td colSpan="6">No complaints found.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
