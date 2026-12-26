import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw, Sliders, ShieldAlert } from "lucide-react";
import { apiGet, apiPost, apiPut } from "../services/api";
import type { RiskConfig, SupplierRisk } from "../types";
import { Badge, riskVariant } from "../components/ui/Badge";
import { LoadingState, ErrorBanner } from "../components/ui/StateViews";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";

export const RiskIntelligencePage: React.FC = () => {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [risks, setRisks] = useState<SupplierRisk[]>([]);
  const [config, setConfig] = useState<RiskConfig | null>(null);
  const [selected, setSelected] = useState<SupplierRisk | null>(null);
  const [catFilter, setCatFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [recalculating, setRecalculating] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [rList, cfg] = await Promise.all([
        apiGet<SupplierRisk[]>("/risk/suppliers", { risk_category: catFilter }),
        apiGet<RiskConfig>("/risk/config"),
      ]);
      setRisks(rList);
      setConfig(cfg);
      if (rList.length > 0 && !selected) setSelected(rList[0]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load risk intelligence");
    } finally {
      setLoading(false);
    }
  }, [catFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRecalculate = async () => {
    setRecalculating(true);
    try {
      const res = await apiPost<{ recalculated_count: number }>("/risk/recalculate");
      addToast(`Recalculated risk scores for ${res.recalculated_count} suppliers`, "success");
      loadData();
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Recalculation failed", "error");
    } finally {
      setRecalculating(false);
    }
  };

  const handleSaveWeights = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    try {
      const updated = await apiPut<RiskConfig>("/risk/config", {
        delivery_reliability_weight: config.delivery_reliability_weight,
        historical_disruption_weight: config.historical_disruption_weight,
        dependency_concentration_weight: config.dependency_concentration_weight,
        geographic_concentration_weight: config.geographic_concentration_weight,
        material_criticality_weight: config.material_criticality_weight,
        supplier_performance_weight: config.supplier_performance_weight,
      });
      setConfig(updated);
      addToast("Risk weights updated & scores recalculated", "success");
      loadData();
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to update weights", "error");
    }
  };

  if (loading && risks.length === 0) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadData} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Risk Intelligence Engine</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Explainable rule-based weighted risk scoring (0–100), distinct from ML disruption probability predictions.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <select value={catFilter} onChange={(e) => setCatFilter(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900">
            <option value="">All Risk Categories</option>
            <option value="Critical Risk">Critical Risk (75–100)</option>
            <option value="High Risk">High Risk (50–74)</option>
            <option value="Medium Risk">Medium Risk (25–49)</option>
            <option value="Low Risk">Low Risk (0–24)</option>
          </select>
          <button
            onClick={handleRecalculate}
            disabled={recalculating}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-royal hover:bg-blue-700 text-white text-xs font-semibold"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${recalculating ? "animate-spin" : ""}`} />
            Recalculate Scores
          </button>
        </div>
      </div>

      {/* Editable Weights Config */}
      {config && (
        <form onSubmit={handleSaveWeights} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Sliders className="w-4 h-4 text-royal" /> Configurable Risk Scoring Weights
            </div>
            {user?.role === "admin" ? (
              <button type="submit" className="px-3.5 py-1.5 rounded-lg bg-navy text-white text-xs font-semibold hover:bg-navy-light">
                Save & Apply Weights
              </button>
            ) : (
              <span className="text-[11px] text-slate-500">Admin role required to edit weights</span>
            )}
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
            {[
              { key: "delivery_reliability_weight", label: "Delivery Reliability" },
              { key: "historical_disruption_weight", label: "Historical Disruption" },
              { key: "dependency_concentration_weight", label: "Dependency Conc." },
              { key: "geographic_concentration_weight", label: "Geographic Conc." },
              { key: "material_criticality_weight", label: "Material Criticality" },
              { key: "supplier_performance_weight", label: "Supplier Performance" },
            ].map((item) => (
              <div key={item.key}>
                <label className="block text-slate-500 mb-1">{item.label}</label>
                <input
                  type="number"
                  step="0.05"
                  min="0"
                  max="1"
                  disabled={user?.role !== "admin"}
                  value={(config as any)[item.key]}
                  onChange={(e) => setConfig({ ...config, [item.key]: Number(e.target.value) })}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 disabled:opacity-60"
                />
              </div>
            ))}
          </div>
        </form>
      )}

      {/* Main Split: Risk Table + Factor Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
          <div className="overflow-x-auto max-h-[540px]">
            <table className="w-full text-xs text-left">
              <thead className="sticky top-0 bg-slate-50 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="py-3 px-4">Supplier</th>
                  <th className="py-3 px-4">Tier</th>
                  <th className="py-3 px-4">Country</th>
                  <th className="py-3 px-4">Score</th>
                  <th className="py-3 px-4">Category</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {risks.map((r) => (
                  <tr
                    key={r.supplier_id}
                    onClick={() => setSelected(r)}
                    className={`cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/40 ${
                      selected?.supplier_id === r.supplier_id ? "bg-blue-50/70 dark:bg-blue-950/30" : ""
                    }`}
                  >
                    <td className="py-2.5 px-4 font-semibold">{r.supplier_name}</td>
                    <td className="py-2.5 px-4">{r.tier}</td>
                    <td className="py-2.5 px-4">{r.country}</td>
                    <td className="py-2.5 px-4 font-bold">{r.overall_score.toFixed(1)}</td>
                    <td className="py-2.5 px-4"><Badge label={r.risk_category} variant={riskVariant(r.risk_category)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Selected Supplier Factor Breakdown */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          {selected ? (
            <div className="space-y-4 text-xs">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">{selected.supplier_name}</h3>
                  <p className="text-slate-500">{selected.supplier_code} • {selected.industry}</p>
                </div>
                <Badge label={`${selected.overall_score}/100`} variant={riskVariant(selected.risk_category)} />
              </div>

              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                {selected.explanation}
              </div>

              <div className="space-y-2.5">
                <div className="font-semibold uppercase text-[11px] text-slate-500">Individual Risk Factors</div>
                {[
                  { label: "Delivery Reliability Risk", val: selected.delivery_reliability_score },
                  { label: "Historical Disruption Risk", val: selected.historical_disruption_score },
                  { label: "Dependency Concentration", val: selected.dependency_concentration_score },
                  { label: "Geographic Concentration", val: selected.geographic_concentration_score },
                  { label: "Material Criticality", val: selected.material_criticality_score },
                  { label: "Supplier Performance Risk", val: selected.supplier_performance_score },
                ].map((f) => (
                  <div key={f.label}>
                    <div className="flex justify-between mb-1">
                      <span>{f.label}</span>
                      <span className="font-semibold">{f.val.toFixed(1)}/100</span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          f.val >= 75 ? "bg-red-500" : f.val >= 50 ? "bg-amber-500" : "bg-royal"
                        }`}
                        style={{ width: `${Math.min(100, f.val)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div>
                <div className="flex items-center gap-1.5 font-semibold uppercase text-[11px] text-slate-500 mb-2">
                  <ShieldAlert className="w-3.5 h-3.5 text-warning" /> Recommended Mitigations
                </div>
                <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
                  {selected.mitigation_actions.map((act, i) => (
                    <li key={i}>{act}</li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Select a supplier to inspect its risk breakdown.</p>
          )}
        </div>
      </div>
    </div>
  );
};
