import React, { useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import CustomersPage from "./pages/CustomersPage";
import MetersPage from "./pages/MetersPage";
import BillingPage from "./pages/BillingPage";
import PaymentsPage from "./pages/PaymentsPage";
import ComplaintsPage from "./pages/ComplaintsPage";
import NotificationsPage from "./pages/NotificationsPage";
import AuditPage from "./pages/AuditPage";

function AppContent() {
  const { user, loading } = useAuth();
  const [page, setPage] = useState("dashboard");

  if (loading) {
    return <div className="login-wrap"><p>Loading...</p></div>;
  }
  if (!user) {
    return <LoginPage />;
  }

  const renderPage = () => {
    switch (page) {
      case "customers": return <CustomersPage />;
      case "meters": return <MetersPage />;
      case "billing": return <BillingPage />;
      case "payments": return <PaymentsPage />;
      case "complaints": return <ComplaintsPage />;
      case "notifications": return <NotificationsPage />;
      case "audit": return <AuditPage />;
      default: return <DashboardPage />;
    }
  };

  return (
    <Layout activePage={page} onNavigate={setPage}>
      {renderPage()}
    </Layout>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
