import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import { ThemeProvider } from "./hooks/useTheme";
import { ToastProvider } from "./hooks/useToast";
import { AppLayout } from "./layouts/AppLayout";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { OverviewDashboardPage } from "./pages/OverviewDashboardPage";
import { SuppliersPage } from "./pages/SuppliersPage";
import { SupplierProfilePage } from "./pages/SupplierProfilePage";
import { DependencyNetworkPage } from "./pages/DependencyNetworkPage";
import { RiskIntelligencePage } from "./pages/RiskIntelligencePage";
import { DisruptionPredictionPage } from "./pages/DisruptionPredictionPage";
import { SupplierPerformancePage } from "./pages/SupplierPerformancePage";
import { AlternativeSuppliersPage } from "./pages/AlternativeSuppliersPage";
import { DataImportPage } from "./pages/DataImportPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { LoadingState } from "./components/ui/StateViews";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F5F7FB] dark:bg-[#0B1324]">
        <LoadingState message="Verifying session..." />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<OverviewDashboardPage />} />
                <Route path="suppliers" element={<SuppliersPage />} />
                <Route path="suppliers/:id" element={<SupplierProfilePage />} />
                <Route path="network" element={<DependencyNetworkPage />} />
                <Route path="risk" element={<RiskIntelligencePage />} />
                <Route path="predictions" element={<DisruptionPredictionPage />} />
                <Route path="performance" element={<SupplierPerformancePage />} />
                <Route path="alternatives" element={<AlternativeSuppliersPage />} />
                <Route path="import" element={<DataImportPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="settings" element={<SettingsPage />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;
