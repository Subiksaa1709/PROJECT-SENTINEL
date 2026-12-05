import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { AppShell } from "@/components/layout/AppShell";
import { LoadingState } from "@/components/common/StateViews";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { MonitoringPage } from "@/pages/MonitoringPage";
import { ServicesPage } from "@/pages/ServicesPage";
import { AnomaliesPage } from "@/pages/AnomaliesPage";
import { AIInsightsPage } from "@/pages/AIInsightsPage";
import { RootCausePage } from "@/pages/RootCausePage";
import { IncidentsPage } from "@/pages/IncidentsPage";
import { RecoveryCenterPage } from "@/pages/RecoveryCenterPage";
import { VerificationPage } from "@/pages/VerificationPage";
import { IncidentHistoryPage } from "@/pages/IncidentHistoryPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { SettingsPage } from "@/pages/SettingsPage";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-black p-8">
        <LoadingState label="Verifying operator session..." />
      </div>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function PublicOnlyRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-black p-8">
        <LoadingState label="Initializing Sentinel..." />
      </div>
    );
  }
  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route
            path="/login"
            element={
              <PublicOnlyRoute>
                <LoginPage />
              </PublicOnlyRoute>
            }
          />
          <Route
            path="/register"
            element={
              <PublicOnlyRoute>
                <RegisterPage />
              </PublicOnlyRoute>
            }
          />

          <Route
            path="/"
            element={
              <ProtectedRoute>
                <AppShell />
              </ProtectedRoute>
            }
          >
            <Route index element={<DashboardPage />} />
            <Route path="monitoring" element={<MonitoringPage />} />
            <Route path="services" element={<ServicesPage />} />
            <Route path="anomalies" element={<AnomaliesPage />} />
            <Route path="ai-insights" element={<AIInsightsPage />} />
            <Route path="root-cause" element={<RootCausePage />} />
            <Route path="incidents" element={<IncidentsPage />} />
            <Route path="recovery" element={<RecoveryCenterPage />} />
            <Route path="verification" element={<VerificationPage />} />
            <Route path="history" element={<IncidentHistoryPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
