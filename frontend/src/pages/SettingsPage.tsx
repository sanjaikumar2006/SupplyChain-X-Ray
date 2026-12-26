import React, { useEffect, useState } from "react";
import { RotateCcw, Shield, Sun, Moon, History } from "lucide-react";
import { apiGet, apiPost } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";
import { useToast } from "../hooks/useToast";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const { darkMode, toggleTheme } = useTheme();
  const { addToast } = useToast();
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);

  useEffect(() => {
    if (user?.role === "admin") {
      apiGet<any[]>("/analytics/audit-logs", { limit: 25 })
        .then(setAuditLogs)
        .catch(() => {});
    }
  }, [user]);

  const handleResetDemo = async () => {
    setConfirmReset(false);
    setResetting(true);
    try {
      await apiPost("/analytics/demo/reset");
      addToast("Synthetic demonstration dataset reset & ML model retrained", "success");
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Reset failed", "error");
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Platform Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">Manage workspace appearance, account details, and demonstration data.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <Shield className="w-4 h-4 text-royal" /> Account & Role
          </div>
          <div className="text-xs space-y-1.5">
            <div><span className="text-slate-500">Name:</span> <strong>{user?.full_name}</strong></div>
            <div><span className="text-slate-500">Email:</span> <strong>{user?.email}</strong></div>
            <div><span className="text-slate-500">Role:</span> <strong className="uppercase text-royal">{user?.role}</strong></div>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold">
            {darkMode ? <Moon className="w-4 h-4 text-cyanaccent" /> : <Sun className="w-4 h-4 text-warning" />}
            Appearance
          </div>
          <p className="text-xs text-slate-500">Toggle between Light and Dark enterprise dashboard themes.</p>
          <button onClick={toggleTheme} className="px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-semibold hover:bg-slate-50 dark:hover:bg-slate-800">
            Switch to {darkMode ? "Light Mode" : "Dark Mode"}
          </button>
        </div>
      </div>

      {user?.role === "admin" && (
        <>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <RotateCcw className="w-4 h-4 text-danger" /> Demonstration Dataset Controls
            </div>
            <p className="text-xs text-slate-500">
              Reset synthetic demonstration records (250 suppliers, 100 materials, 500 relationships, 1,000 POs, 1,500 deliveries, 100 disruptions) and retrain the ML model. Imported records are preserved.
            </p>
            <button
              onClick={() => setConfirmReset(true)}
              disabled={resetting}
              className="px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold disabled:opacity-60"
            >
              {resetting ? "Resetting..." : "Reset Synthetic Demo Data"}
            </button>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <History className="w-4 h-4 text-royal" /> Security Audit Logs
            </div>
            <div className="overflow-x-auto max-h-64">
              <table className="w-full text-xs text-left">
                <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <tr><th className="py-2">Action</th><th className="py-2">Resource</th><th className="py-2">Details</th><th className="py-2">Time</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {auditLogs.map((l) => (
                    <tr key={l.id}>
                      <td className="py-2 font-semibold">{l.action}</td>
                      <td className="py-2">{l.resource_type}</td>
                      <td className="py-2 text-slate-500">{l.details}</td>
                      <td className="py-2 text-slate-400">{new Date(l.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      <ConfirmDialog
        open={confirmReset}
        title="Reset Synthetic Demo Data"
        message="This will regenerate all synthetic demonstration records, recalculate risk scores, and retrain the ML model."
        confirmLabel="Reset Demo Data"
        danger
        onConfirm={handleResetDemo}
        onCancel={() => setConfirmReset(false)}
      />
    </div>
  );
};
