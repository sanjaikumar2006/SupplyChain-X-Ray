import React, { useCallback, useEffect, useState } from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import { apiDownload, apiGet } from "../services/api";
import { LoadingState, ErrorBanner } from "../components/ui/StateViews";
import { useToast } from "../hooks/useToast";

const REPORT_TYPES = [
  { id: "risk", label: "Supplier Risk Report" },
  { id: "performance", label: "Delivery Performance Report" },
  { id: "dependencies", label: "Dependency Analysis Report" },
  { id: "disruptions", label: "Disruption Prediction Report" },
];

export const ReportsPage: React.FC = () => {
  const { addToast } = useToast();
  const [reportType, setReportType] = useState("risk");
  const [reportData, setReportData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadReport = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiGet(`/reports/${reportType}`);
      setReportData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load report");
    } finally {
      setLoading(false);
    }
  }, [reportType]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handleExport = async (fmt: "csv" | "xlsx" | "pdf") => {
    try {
      await apiDownload(`/reports/export?report_type=${reportType}&format=${fmt}`, `supplychain_${reportType}_report.${fmt}`);
      addToast(`Exported ${fmt.toUpperCase()} report`, "success");
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Export failed", "error");
    }
  };

  const columns = reportData?.rows?.length ? Object.keys(reportData.rows[0]) : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Analytics & Reports</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Generate and export enterprise intelligence reports in PDF, Excel (.xlsx), and CSV formats.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button onClick={() => handleExport("csv")} className="flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold hover:bg-slate-50">
            <Download className="w-3.5 h-3.5" /> CSV
          </button>
          <button onClick={() => handleExport("xlsx")} className="flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold hover:bg-slate-50">
            <Download className="w-3.5 h-3.5 text-success" /> Excel
          </button>
          <button onClick={() => handleExport("pdf")} className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-royal text-white text-xs font-semibold hover:bg-blue-700">
            <Download className="w-3.5 h-3.5" /> Export PDF
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {REPORT_TYPES.map((rt) => (
          <button
            key={rt.id}
            onClick={() => setReportType(rt.id)}
            className={`px-4 py-2 rounded-lg text-xs font-semibold border transition-colors ${
              reportType === rt.id
                ? "bg-navy text-white border-navy"
                : "bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300"
            }`}
          >
            {rt.label}
          </button>
        ))}
      </div>

      {loading ? <LoadingState /> : error ? <ErrorBanner message={error} onRetry={loadReport} /> : (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
          <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2 font-semibold">
              <FileSpreadsheet className="w-4 h-4 text-royal" />
              {REPORT_TYPES.find((r) => r.id === reportType)?.label} ({reportData?.count || 0} records)
            </div>
            <span className="text-slate-500">Generated: {reportData?.generated_at ? new Date(reportData.generated_at).toLocaleString() : ""}</span>
          </div>
          <div className="overflow-x-auto max-h-[520px]">
            <table className="w-full text-xs text-left">
              <thead className="sticky top-0 bg-slate-50 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-[11px] uppercase text-slate-500">
                <tr>{columns.map((c) => <th key={c} className="py-3 px-4">{c}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {(reportData?.rows || []).slice(0, 100).map((row: any, idx: number) => (
                  <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    {columns.map((c) => <td key={c} className="py-2.5 px-4">{String(row[c] ?? "")}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
