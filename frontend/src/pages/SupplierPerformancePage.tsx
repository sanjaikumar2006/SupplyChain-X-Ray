import React, { useCallback, useEffect, useState } from "react";
import { BarChart3, ArrowUpDown } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Legend } from "recharts";
import { apiGet } from "../services/api";
import { Badge } from "../components/ui/Badge";
import { LoadingState, ErrorBanner } from "../components/ui/StateViews";

export const SupplierPerformancePage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [category, setCategory] = useState("");
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadPerf = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiGet("/analytics/performance", { category, limit: 60 });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load performance analytics");
    } finally {
      setLoading(false);
    }
  }, [category]);

  useEffect(() => {
    loadPerf();
  }, [loadPerf]);

  const toggleCompare = (id: number) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    );
  };

  if (loading && !data) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadPerf} />;
  if (!data) return null;

  const compared = data.leaderboard.filter((s: any) => compareIds.includes(s.supplier_id));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Supplier Performance Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            On-time delivery rate, fulfillment, quality rejection, and side-by-side supplier comparison.
          </p>
        </div>
        <select value={category} onChange={(e) => setCategory(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900">
          <option value="">All Categories</option>
          {data.category_summary.map((c: any) => (
            <option key={c.category} value={c.category}>{c.category}</option>
          ))}
        </select>
      </div>

      {/* Category Performance Chart */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
        <div className="flex items-center gap-2 text-sm font-semibold mb-4">
          <BarChart3 className="w-4 h-4 text-royal" /> Material Category Performance Comparison
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.category_summary}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="category" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="avg_on_time_rate" name="Avg On-Time (%)" fill="#2563EB" radius={[4, 4, 0, 0]} />
              <Bar dataKey="avg_fulfillment_rate" name="Avg Fulfillment (%)" fill="#16A34A" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Comparison Strip */}
      {compared.length > 0 && (
        <div className="bg-white dark:bg-slate-900 border border-royal/40 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-royal">
              <ArrowUpDown className="w-4 h-4" /> Side-by-Side Comparison ({compared.length}/4)
            </div>
            <button onClick={() => setCompareIds([])} className="text-xs text-slate-500 hover:underline">Clear</button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            {compared.map((c: any) => (
              <div key={c.supplier_id} className="p-3.5 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 space-y-1.5">
                <div className="font-bold text-sm">{c.supplier_name}</div>
                <div className="text-slate-500">{c.country} • {c.tier}</div>
                <div className="flex justify-between pt-1"><span>Perf. Score:</span><strong>{c.performance_score}</strong></div>
                <div className="flex justify-between"><span>On-Time Rate:</span><strong>{c.on_time_delivery_rate}%</strong></div>
                <div className="flex justify-between"><span>Avg Delay:</span><strong>{c.avg_delivery_delay} d</strong></div>
                <div className="flex justify-between"><span>Fulfillment:</span><strong>{c.order_fulfillment_rate}%</strong></div>
                <div className="flex justify-between"><span>Rejection:</span><strong>{c.quality_rejection_rate}%</strong></div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Leaderboard */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-semibold">Supplier Performance Leaderboard</h3>
          <span className="text-xs text-slate-500">Select up to 4 suppliers to compare</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="py-3 px-4">Compare</th>
                <th className="py-3 px-4">Supplier</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4">On-Time Rate</th>
                <th className="py-3 px-4">Avg Delay</th>
                <th className="py-3 px-4">Fulfillment</th>
                <th className="py-3 px-4">Rejection</th>
                <th className="py-3 px-4">Perf. Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {data.leaderboard.map((s: any) => (
                <tr key={s.supplier_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 px-4">
                    <input
                      type="checkbox"
                      checked={compareIds.includes(s.supplier_id)}
                      onChange={() => toggleCompare(s.supplier_id)}
                      className="rounded border-slate-300"
                    />
                  </td>
                  <td className="py-2.5 px-4 font-semibold">{s.supplier_name} <span className="text-slate-400 font-normal">({s.supplier_code})</span></td>
                  <td className="py-2.5 px-4">{s.category}</td>
                  <td className="py-2.5 px-4 font-medium">{s.on_time_delivery_rate}%</td>
                  <td className="py-2.5 px-4">{s.avg_delivery_delay} d</td>
                  <td className="py-2.5 px-4">{s.order_fulfillment_rate}%</td>
                  <td className="py-2.5 px-4">{s.quality_rejection_rate}%</td>
                  <td className="py-2.5 px-4">
                    <Badge label={String(s.performance_score)} variant={s.performance_score >= 85 ? "low" : s.performance_score >= 70 ? "medium" : "high"} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
