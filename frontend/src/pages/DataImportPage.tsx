import React, { useState } from "react";
import { UploadCloud, Download, FileSpreadsheet, AlertCircle, CheckCircle2 } from "lucide-react";
import { apiDownload, apiUpload } from "../services/api";
import { useToast } from "../hooks/useToast";

const DATASETS = [
  { id: "suppliers", label: "Suppliers", endpoint: "/import/suppliers" },
  { id: "deliveries", label: "Delivery Records", endpoint: "/import/deliveries" },
  { id: "relationships", label: "Supplier Dependencies", endpoint: "/import/relationships" },
  { id: "purchase_orders", label: "Purchase Orders", endpoint: "/import/purchase-orders" },
  { id: "materials", label: "Materials", endpoint: "/import/materials" },
  { id: "disruptions", label: "Historical Disruptions", endpoint: "/import/disruptions" },
];

export const DataImportPage: React.FC = () => {
  const { addToast } = useToast();
  const [datasetType, setDatasetType] = useState("suppliers");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<any>(null);
  const [importResult, setImportResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const handleFileSelect = async (selectedFile: File | null) => {
    setFile(selectedFile);
    setImportResult(null);
    if (!selectedFile) {
      setPreview(null);
      return;
    }
    const fd = new FormData();
    fd.append("file", selectedFile);
    try {
      const res = await apiUpload("/import/preview", fd);
      setPreview(res);
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to preview file", "error");
    }
  };

  const handleImport = async () => {
    if (!file) return;
    const ds = DATASETS.find((d) => d.id === datasetType);
    if (!ds) return;
    setBusy(true);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await apiUpload<any>(ds.endpoint, fd);
      setImportResult(res);
      addToast(`Imported ${res.inserted_count} records (${res.error_count} errors)`, res.error_count > 0 ? "info" : "success");
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Import failed", "error");
    } finally {
      setBusy(false);
    }
  };

  const downloadErrorReport = () => {
    if (!importResult?.errors?.length) return;
    const csv = ["row,reason", ...importResult.errors.map((e: any) => `${e.row},"${String(e.reason).replace(/"/g, '""')}"`)].join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${datasetType}_validation_errors.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Data Import & Management</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload CSV or Excel datasets with automated validation, missing-value detection, and error reporting.
        </p>
      </div>

      {/* Templates */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
        <div className="flex items-center gap-2 text-sm font-semibold mb-3">
          <FileSpreadsheet className="w-4 h-4 text-royal" /> Download CSV Templates
        </div>
        <div className="flex flex-wrap gap-2.5">
          {DATASETS.map((d) => (
            <button
              key={d.id}
              onClick={() => apiDownload(`/import/templates/${d.id}`, `${d.id}_template.csv`)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              <Download className="w-3.5 h-3.5 text-royal" /> {d.label}
            </button>
          ))}
        </div>
      </div>

      {/* Upload Box */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold mb-1.5">Target Dataset</label>
            <select
              value={datasetType}
              onChange={(e) => setDatasetType(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
            >
              {DATASETS.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1.5">CSV / Excel File (.csv, .xlsx, .xls)</label>
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={(e) => handleFileSelect(e.target.files?.[0] || null)}
              className="w-full text-xs file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-royal file:text-white file:font-semibold hover:file:bg-blue-700"
            />
          </div>
        </div>

        {preview && (
          <div className="space-y-3 pt-2">
            <div className="flex flex-wrap items-center gap-4 text-xs bg-slate-50 dark:bg-slate-800/60 p-3 rounded-lg border border-slate-200 dark:border-slate-700">
              <span><strong>File:</strong> {preview.filename}</span>
              <span><strong>Rows:</strong> {preview.total_rows}</span>
              <span><strong>Duplicate Rows:</strong> {preview.duplicate_rows}</span>
              <span><strong>Columns:</strong> {preview.columns.length}</span>
            </div>
            <div className="overflow-x-auto max-h-56 border border-slate-200 dark:border-slate-800 rounded-lg">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-800 text-[11px] uppercase text-slate-500">
                  <tr>{preview.columns.map((c: string) => <th key={c} className="py-2 px-3">{c}</th>)}</tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {preview.preview.map((row: any, i: number) => (
                    <tr key={i}>{preview.columns.map((c: string) => <td key={c} className="py-1.5 px-3">{String(row[c] ?? "")}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
            <button
              onClick={handleImport}
              disabled={busy}
              className="flex items-center gap-2 px-5 py-2.5 rounded-lg bg-royal hover:bg-blue-700 text-white text-xs font-semibold disabled:opacity-60"
            >
              <UploadCloud className="w-4 h-4" /> {busy ? "Validating & Importing..." : "Validate & Import Dataset"}
            </button>
          </div>
        )}

        {importResult && (
          <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/60 space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-sm">
                {importResult.error_count === 0 ? (
                  <CheckCircle2 className="w-4 h-4 text-success" />
                ) : (
                  <AlertCircle className="w-4 h-4 text-warning" />
                )}
                Import Summary: {importResult.inserted_count} inserted, {importResult.error_count} invalid/skipped
              </div>
              {importResult.error_count > 0 && (
                <button onClick={downloadErrorReport} className="px-3 py-1.5 rounded-lg bg-red-600 text-white font-semibold hover:bg-red-700">
                  Download Error Report CSV
                </button>
              )}
            </div>
            {importResult.errors?.length > 0 && (
              <ul className="list-disc pl-5 text-red-600 dark:text-red-400 max-h-32 overflow-y-auto">
                {importResult.errors.slice(0, 15).map((e: any, idx: number) => (
                  <li key={idx}>Row {e.row}: {e.reason}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
