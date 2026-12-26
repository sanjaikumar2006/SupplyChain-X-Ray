import React, { useEffect, useState } from "react";
import { GitCompareArrows, CheckCircle2 } from "lucide-react";
import { apiGet } from "../services/api";
import type { SupplierRisk } from "../types";
import { Badge, riskVariant } from "../components/ui/Badge";
import { LoadingState, ErrorBanner, EmptyState } from "../components/ui/StateViews";

export const AlternativeSuppliersPage: React.FC = () => {
  const [riskSuppliers, setRiskSuppliers] = useState<SupplierRisk[]>([]);
  const [selectedId, setSelectedId] = useState<number | "">("");
  const [recData, setRecData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [loadingRecs, setLoadingRecs] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiGet<SupplierRisk[]>("/risk/suppliers", { limit: 250 })
      .then((res) => {
        setRiskSuppliers(res);
        if (res.length > 0) setSelectedId(res[0].supplier_id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load suppliers"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    setLoadingRecs(true);
    apiGet(`/recommendations/${selectedId}`, { limit: 10 })
      .then((res) => setRecData(res))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load recommendations"))
      .finally(() => setLoadingRecs(false));
  }, [selectedId]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorBanner message={error} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Alternative Supplier Recommendations</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Weighted ranking engine based on material compatibility, reliability, risk score, and geographic diversification.
          </p>
        </div>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(Number(e.target.value))}
          className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 min-w-[280px]"
        >
          {riskSuppliers.map((s) => (
            <option key={s.supplier_id} value={s.supplier_id}>
              {s.supplier_name} — Risk {s.overall_score.toFixed(1)} ({s.risk_category})
            </option>
          ))}
        </select>
      </div>

      {recData?.target_supplier && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="text-xs uppercase text-slate-500 font-semibold">Target Supplier to Replace / Backfill</div>
            <div className="text-lg font-bold text-slate-900 dark:text-white mt-0.5">{recData.target_supplier.supplier_name}</div>
            <div className="text-xs text-slate-500">
              {recData.target_supplier.supplier_code} • Material: {recData.target_supplier.material_supplied} • {recData.target_supplier.country}
            </div>
          </div>
          <Badge
            label={`Risk: ${recData.target_supplier.risk_score ?? "N/A"} (${recData.target_supplier.risk_category})`}
            variant={riskVariant(recData.target_supplier.risk_category)}
          />
        </div>
      )}

      {loadingRecs ? (
        <LoadingState message="Ranking compatible alternative suppliers..." />
      ) : !recData?.recommendations || recData.recommendations.length === 0 ? (
        <EmptyState title="No compatible alternative suppliers found" subtitle="Import or add more suppliers in this material category to generate alternatives." />
      ) : (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
          <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center gap-2 text-sm font-semibold">
            <GitCompareArrows className="w-4 h-4 text-royal" /> Recommended Alternatives Comparison
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="py-3 px-4">Supplier Name</th>
                  <th className="py-3 px-4">Material Compatibility</th>
                  <th className="py-3 px-4">Delivery Reliability</th>
                  <th className="py-3 px-4">Est. Cost / Capacity</th>
                  <th className="py-3 px-4">Risk Score</th>
                  <th className="py-3 px-4">Rec. Score</th>
                  <th className="py-3 px-4">Explanation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {recData.recommendations.map((r: any) => (
                  <tr key={r.supplier_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-900 dark:text-white">{r.supplier_name}</div>
                      <div className="text-[11px] text-slate-500">{r.country} • {r.tier}</div>
                    </td>
                    <td className="py-3 px-4 font-semibold text-royal">{r.material_compatibility}%</td>
                    <td className="py-3 px-4 font-medium">{r.delivery_reliability}%</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">
                      {r.unit_cost_index !== null && r.unit_cost_index !== undefined
                        ? `Cost Idx: ${r.unit_cost_index}`
                        : "Cost: Not in dataset"}
                      <br />
                      {r.available_capacity_pct !== null && r.available_capacity_pct !== undefined
                        ? `Cap: ${r.available_capacity_pct}%`
                        : "Cap: Not in dataset"}
                    </td>
                    <td className="py-3 px-4">
                      <Badge label={`${r.risk_score} (${r.risk_category})`} variant={riskVariant(r.risk_category)} />
                    </td>
                    <td className="py-3 px-4">
                      <div className="inline-flex items-center gap-1 font-bold text-success">
                        <CheckCircle2 className="w-3.5 h-3.5" /> {r.recommendation_score}
                      </div>
                    </td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400 max-w-xs">{r.explanation}</td>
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
