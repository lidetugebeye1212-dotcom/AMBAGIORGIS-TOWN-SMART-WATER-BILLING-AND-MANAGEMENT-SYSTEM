import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";

export default function AuditPage() {
  const [logs, setLogs] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiRequest("/audit/").then((res) => setLogs(res.results || res)).catch((e) => setErr(e.message));
  }, []);

  return (
    <div>
      <div className="page-header"><h1 className="page-title">Audit Logs (Read-Only)</h1></div>
      {err && <div className="alert alert-error">{err}</div>}
      <div className="card table-wrap">
        <table>
          <thead><tr><th>Timestamp</th><th>User</th><th>Action</th><th>Model</th><th>Object ID</th><th>Details</th></tr></thead>
          <tbody>
            {logs.map((l) => (
              <tr key={l.id}>
                <td>{l.timestamp}</td>
                <td>{l.username}</td>
                <td><code>{l.action}</code></td>
                <td>{l.model_name}</td>
                <td>{l.object_id}</td>
                <td style={{ fontSize: "0.8rem" }}>{JSON.stringify(l.details)}</td>
              </tr>
            ))}
            {!logs.length && <tr><td colSpan="6">No audit logs recorded.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
