import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search, Download, Edit2, Trash2, Eye, ChevronLeft, ChevronRight } from "lucide-react";
import { apiDelete, apiDownload, apiGet, apiPost, apiPut } from "../services/api";
import type { PaginatedSuppliers, Supplier } from "../types";
import { Badge, riskVariant } from "../components/ui/Badge";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { LoadingState, EmptyState, ErrorBanner } from "../components/ui/StateViews";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";

const EMPTY_FORM = {
  supplier_code: "",
  supplier_name: "",
  company_name: "",
  tier: "Tier 1",
  industry: "Automotive",
  supplier_category: "Precision Metals",
  material_supplied: "",
  country: "United States",
  state: "",
  city: "",
  contact_email: "",
  contact_number: "",
  delivery_reliability: 92,
  avg_delivery_time: 7,
  historical_delay_count: 0,
  order_volume: 500,
  supplier_status: "Active",
};

export const SuppliersPage: React.FC = () => {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [data, setData] = useState<PaginatedSuppliers | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [tier, setTier] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [sortBy, setSortBy] = useState("id");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingSupplier, setEditingSupplier] = useState<Supplier | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<Supplier | null>(null);

  const fetchSuppliers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiGet<PaginatedSuppliers>("/suppliers", {
        page,
        page_size: 15,
        search,
        tier,
        status: statusFilter,
        sort_by: sortBy,
        sort_order: sortOrder,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load suppliers");
    } finally {
      setLoading(false);
    }
  }, [page, search, tier, statusFilter, sortBy, sortOrder]);

  useEffect(() => {
    fetchSuppliers();
  }, [fetchSuppliers]);

  const openAdd = () => {
    setEditingSupplier(null);
    setForm({ ...EMPTY_FORM, supplier_code: `SUP-${Math.floor(1000 + Math.random() * 9000)}` });
    setModalOpen(true);
  };

  const openEdit = (s: Supplier) => {
    setEditingSupplier(s);
    setForm({
      supplier_code: s.supplier_code,
      supplier_name: s.supplier_name,
      company_name: s.company_name,
      tier: s.tier,
      industry: s.industry,
      supplier_category: s.supplier_category,
      material_supplied: s.material_supplied,
      country: s.country,
      state: s.state,
      city: s.city,
      contact_email: s.contact_email,
      contact_number: s.contact_number,
      delivery_reliability: s.delivery_reliability,
      avg_delivery_time: s.avg_delivery_time,
      historical_delay_count: s.historical_delay_count,
      order_volume: s.order_volume,
      supplier_status: s.supplier_status,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editingSupplier) {
        await apiPut(`/suppliers/${editingSupplier.id}`, form);
        addToast("Supplier updated successfully", "success");
      } else {
        await apiPost("/suppliers", form);
        addToast("Supplier added successfully", "success");
      }
      setModalOpen(false);
      fetchSuppliers();
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to save supplier", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiDelete(`/suppliers/${deleteTarget.id}`);
      addToast(`Deleted ${deleteTarget.supplier_name}`, "success");
      setDeleteTarget(null);
      fetchSuppliers();
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to delete supplier", "error");
    }
  };

  const handleExport = async () => {
    try {
      await apiDownload("/reports/export?report_type=performance&format=csv", "suppliers_export.csv");
      addToast("Exported supplier data CSV", "success");
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Export failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Supplier Management</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Manage supplier profiles, reliability metrics, and risk status across all tiers.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={handleExport}
            className="flex items-center gap-2 px-3.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            <Download className="w-4 h-4" /> Export CSV
          </button>
          <button
            onClick={openAdd}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-royal hover:bg-blue-700 text-white text-xs font-semibold shadow-sm"
          >
            <Plus className="w-4 h-4" /> Add Supplier
          </button>
        </div>
      </div>

      {/* Search & Filter */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            placeholder="Search by name, code, material, country..."
            className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
        </div>
        <select value={tier} onChange={(e) => { setTier(e.target.value); setPage(1); }} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
          <option value="">All Tiers</option>
          <option value="Manufacturer">Manufacturer</option>
          <option value="Tier 1">Tier 1</option>
          <option value="Tier 2">Tier 2</option>
          <option value="Tier 3">Tier 3</option>
          <option value="Raw Material">Raw Material</option>
        </select>
        <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
          <option value="">All Statuses</option>
          <option value="Active">Active</option>
          <option value="Watchlist">Watchlist</option>
          <option value="Suspended">Suspended</option>
        </select>
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
          <option value="id">Sort: Default</option>
          <option value="supplier_name">Sort: Name</option>
          <option value="delivery_reliability">Sort: Reliability</option>
          <option value="avg_delivery_time">Sort: Delivery Time</option>
          <option value="historical_delay_count">Sort: Delays</option>
        </select>
        <button
          onClick={() => setSortOrder((o) => (o === "asc" ? "desc" : "asc"))}
          className="px-3 py-2 text-xs font-medium rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          {sortOrder === "asc" ? "Asc ↑" : "Desc ↓"}
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={fetchSuppliers} />}

      {loading ? (
        <LoadingState />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No suppliers found" subtitle="Adjust your search or filters, or add/import new supplier records." />
      ) : (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 text-[11px] font-semibold uppercase text-slate-500 dark:text-slate-400">
                  <th className="py-3 px-4">Supplier</th>
                  <th className="py-3 px-4">Tier</th>
                  <th className="py-3 px-4">Material</th>
                  <th className="py-3 px-4">Country</th>
                  <th className="py-3 px-4">Reliability</th>
                  <th className="py-3 px-4">Risk Score</th>
                  <th className="py-3 px-4">Source</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800 text-xs">
                {data.items.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-4">
                      <Link to={`/suppliers/${s.id}`} className="font-semibold text-royal hover:underline">
                        {s.supplier_name}
                      </Link>
                      <div className="text-[11px] text-slate-500">{s.supplier_code} • {s.company_name}</div>
                    </td>
                    <td className="py-3 px-4"><Badge label={s.tier} variant="info" /></td>
                    <td className="py-3 px-4 text-slate-700 dark:text-slate-300">{s.material_supplied}</td>
                    <td className="py-3 px-4 text-slate-700 dark:text-slate-300">{s.country}</td>
                    <td className="py-3 px-4 font-medium">{s.delivery_reliability.toFixed(1)}%</td>
                    <td className="py-3 px-4">
                      {s.latest_risk_score !== null && s.latest_risk_score !== undefined ? (
                        <Badge
                          label={`${s.latest_risk_score.toFixed(1)} (${s.latest_risk_category})`}
                          variant={riskVariant(s.latest_risk_category)}
                        />
                      ) : (
                        <Badge label="Unscored" />
                      )}
                    </td>
                    <td className="py-3 px-4">
                      <Badge label={s.data_source} variant={s.data_source === "synthetic" ? "synthetic" : "imported"} />
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Link to={`/suppliers/${s.id}`} title="View Profile" className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300">
                          <Eye className="w-3.5 h-3.5" />
                        </Link>
                        <button onClick={() => openEdit(s)} title="Edit" className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300">
                          <Edit2 className="w-3.5 h-3.5" />
                        </button>
                        {user?.role === "admin" && (
                          <button onClick={() => setDeleteTarget(s)} title="Delete" className="p-1.5 rounded hover:bg-red-50 dark:hover:bg-red-950/50 text-red-600">
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between px-4 py-3 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-400">
            <span>Showing page {data.page} of {data.total_pages} ({data.total} total)</span>
            <div className="flex items-center gap-2">
              <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40">
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button disabled={page >= data.total_pages} onClick={() => setPage((p) => p + 1)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40">
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Add/Edit Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 overflow-y-auto">
          <form onSubmit={handleSave} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl shadow-xl max-w-2xl w-full p-6 space-y-4">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              {editingSupplier ? `Edit ${editingSupplier.supplier_name}` : "Add New Supplier"}
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block font-medium mb-1">Supplier Code *</label>
                <input required disabled={!!editingSupplier} value={form.supplier_code} onChange={(e) => setForm({ ...form, supplier_code: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 disabled:opacity-60" />
              </div>
              <div>
                <label className="block font-medium mb-1">Supplier Name *</label>
                <input required value={form.supplier_name} onChange={(e) => setForm({ ...form, supplier_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Company Name *</label>
                <input required value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Tier</label>
                <select value={form.tier} onChange={(e) => setForm({ ...form, tier: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                  <option value="Manufacturer">Manufacturer</option>
                  <option value="Tier 1">Tier 1</option>
                  <option value="Tier 2">Tier 2</option>
                  <option value="Tier 3">Tier 3</option>
                  <option value="Raw Material">Raw Material</option>
                </select>
              </div>
              <div>
                <label className="block font-medium mb-1">Industry *</label>
                <input required value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Category *</label>
                <input required value={form.supplier_category} onChange={(e) => setForm({ ...form, supplier_category: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Material Supplied *</label>
                <input required value={form.material_supplied} onChange={(e) => setForm({ ...form, material_supplied: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Country *</label>
                <input required value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Delivery Reliability (%)</label>
                <input type="number" step="0.1" min="0" max="100" value={form.delivery_reliability} onChange={(e) => setForm({ ...form, delivery_reliability: Number(e.target.value) })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Avg Delivery Time (days)</label>
                <input type="number" step="0.1" min="0" value={form.avg_delivery_time} onChange={(e) => setForm({ ...form, avg_delivery_time: Number(e.target.value) })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Historical Delay Count</label>
                <input type="number" min="0" value={form.historical_delay_count} onChange={(e) => setForm({ ...form, historical_delay_count: Number(e.target.value) })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </div>
              <div>
                <label className="block font-medium mb-1">Status</label>
                <select value={form.supplier_status} onChange={(e) => setForm({ ...form, supplier_status: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                  <option value="Active">Active</option>
                  <option value="Watchlist">Watchlist</option>
                  <option value="Suspended">Suspended</option>
                </select>
              </div>
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 text-xs font-medium rounded-lg border border-slate-300 dark:border-slate-700">
                Cancel
              </button>
              <button type="submit" disabled={saving} className="px-4 py-2 text-xs font-semibold rounded-lg bg-royal text-white hover:bg-blue-700 disabled:opacity-60">
                {saving ? "Saving..." : "Save Supplier"}
              </button>
            </div>
          </form>
        </div>
      )}

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete Supplier"
        message={`Are you sure you want to delete ${deleteTarget?.supplier_name}? This will also remove associated deliveries and relationships.`}
        confirmLabel="Delete"
        danger
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
};
