import React from "react";
import {
  Activity,
  Banknote,
  Bell,
  Droplets,
  FileText,
  Gauge,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  ShieldCheck,
  Users,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function Layout({ activePage, onNavigate, children }) {
  const { user, logout } = useAuth();
  const isAdmin = user?.is_super_admin;
  const role = user?.role;

  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard, show: true },
    { id: "customers", label: "Customers", icon: Users, show: true },
    { id: "meters", label: "Meters & Readings", icon: Gauge, show: true },
    {
      id: "billing",
      label: "Tariffs & Billing",
      icon: FileText,
      show: isAdmin || role === "BILLING_OFFICER" || role === "PAYMENT_OFFICER",
    },
    {
      id: "payments",
      label: "Bank Payments",
      icon: Banknote,
      show: isAdmin || role === "PAYMENT_OFFICER" || role === "BILLING_OFFICER",
    },
    {
      id: "complaints",
      label: "Complaints",
      icon: MessageSquare,
      show: isAdmin || role === "BILLING_OFFICER",
    },
    {
      id: "notifications",
      label: "Notifications",
      icon: Bell,
      show: isAdmin || role === "BILLING_OFFICER",
    },
    {
      id: "audit",
      label: "Audit Logs",
      icon: ShieldCheck,
      show: isAdmin,
    },
  ].filter((item) => item.show);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <Droplets size={22} color="#38bdf8" />
          <span>Ambagiorgis Water</span>
        </div>
        <div className="sidebar-role">
          {user?.full_name} &bull; {user?.role_display}
        </div>
        <ul className="nav-list">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <li key={item.id}>
                <button
                  className={`nav-btn ${activePage === item.id ? "active" : ""}`}
                  onClick={() => onNavigate(item.id)}
                >
                  <Icon size={17} />
                  <span>{item.label}</span>
                </button>
              </li>
            );
          })}
        </ul>
        <button className="nav-btn" onClick={logout} style={{ marginTop: "1rem", borderTop: "1px solid rgba(255,255,255,0.15)" }}>
          <LogOut size={17} />
          <span>Logout ({user?.username})</span>
        </button>
      </aside>
      <main className="main-content">{children}</main>
    </div>
  );
}
