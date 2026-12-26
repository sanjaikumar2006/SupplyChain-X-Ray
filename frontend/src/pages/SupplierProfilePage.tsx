import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, GitBranch, ShieldAlert, Truck, AlertTriangle } from "lucide-react";
import { apiGet } from "../services/api";
import { Badge, riskVariant } from "../components/ui/Badge";
import { LoadingState, ErrorBanner } from "../components/ui/StateViews";

export const SupplierProfilePage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [profile, setProfile] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    apiGet(`/suppliers/${id}/profile`)
      .then((res) => setProfile(res))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load supplier profile"))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorBanner message={error} />;
  if (!profile) return null;

  const { supplier, risk_score, ml_prediction, dependencies, deliveries, disruptions } = profile;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Link to="/suppliers" className="p-2 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800">
          <ArrowLeft className="w-4 h-4" />
        </Link>
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{supplier.supplier_name}</h1>
            <Badge label={supplier.tier} variant="info" />
            <Badge label={supplier.data_source} variant={supplier.data_source === "synthetic" ? "synthetic" : "imported"} />
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            {supplier.supplier_code} • {supplier.company_name} • {supplier.city ? `${supplier.city}, ` : ""}{supplier.country}
          </p>
        </div>
      </div>

      {/* Top Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-500 mb-3">
            <Truck className="w-4 h-4 text-royal" /> Operational Overview
          </div>
          <dl className="space-y-2 text-xs">
            <div className="flex justify-between"><dt className="text-slate-500">Material Supplied</dt><dd className="font-semibold">{supplier.material_supplied}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Category</dt><dd className="font-medium">{supplier.supplier_category}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Delivery Reliability</dt><dd className="font-semibold">{supplier.delivery_reliability}%</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Avg Lead Time</dt><dd className="font-medium">{supplier.avg_delivery_time} days</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Fulfillment Rate</dt><dd className="font-medium">{supplier.order_fulfillment_rate}%</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Quality Rejection</dt><dd className="font-medium">{supplier.quality_rejection_rate}%</dd></div>
          </dl>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-500 mb-3">
            <ShieldAlert className="w-4 h-4 text-warning" /> Rule-Based Risk & ML Prediction
          </div>
          {risk_score ? (
            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Rule-Based Risk Score</span>
                <Badge label={`${risk_score.overall_score}/100 (${risk_score.risk_category})`} variant={riskVariant(risk_score.risk_category)} />
              </div>
              <p className="text-slate-600 dark:text-slate-400">{risk_score.explanation}</p>
            </div>
          ) : <p className="text-xs text-slate-500">No risk score calculated.</p>}
          {ml_prediction && (
            <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 text-xs space-y-1">
              <div className="flex justify-between">
                <span className="text-slate-500">ML Disruption Probability ({ml_prediction.model_name})</span>
                <span className="font-bold text-danger">{(ml_prediction.disruption_probability * 100).toFixed(1)}%</span>
              </div>
              <div className="text-[11px] text-slate-400">
                Confidence: {(ml_prediction.confidence * 100).toFixed(1)}% • {ml_prediction.is_baseline_fallback ? "Rule Baseline" : "Trained ML Model"}
              </div>
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-500 mb-3">
            <GitBranch className="w-4 h-4 text-cyanaccent" /> Dependency Connections
          </div>
          {dependencies?.found ? (
            <div className="space-y-2 text-xs">
              <div className="flex justify-between"><span className="text-slate-500">Upstream Suppliers</span><span className="font-semibold">{dependencies.upstream.length}</span></div>
              <div className="flex justify-between"><span className="text-slate-500">Downstream Impacted</span><span className="font-semibold">{dependencies.downstream.length} ({dependencies.descendants_count} total)</span></div>
              <div className="flex justify-between"><span className="text-slate-500">Betweenness Centrality</span><span className="font-medium">{dependencies.metrics.betweenness_centrality}</span></div>
              <div className="flex justify-between"><span className="text-slate-500">Single-Source Dependent</span><span className="font-semibold">{dependencies.metrics.is_single_source_dependent ? "Yes" : "No"}</span></div>
            </div>
          ) : <p className="text-xs text-slate-500">No network connections recorded.</p>}
        </div>
      </div>

      {/* Deliveries & Disruptions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <h3 className="text-sm font-semibold mb-3">Recent Delivery History ({deliveries.length})</h3>
          {deliveries.length === 0 ? <p className="text-xs text-slate-500">No deliveries recorded.</p> : (
            <div className="overflow-x-auto max-h-72">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                    <th className="py-2">Code</th><th className="py-2">Scheduled</th><th className="py-2">Delay</th><th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {deliveries.map((d: any) => (
                    <tr key={d.id}>
                      <td className="py-2 font-medium">{d.delivery_code}</td>
                      <td className="py-2">{d.scheduled_date}</td>
                      <td className="py-2">{d.delay_days} d</td>
                      <td className="py-2"><Badge label={d.status} variant={d.status === "On-Time" ? "low" : d.status === "Delayed" ? "medium" : "critical"} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle className="w-4 h-4 text-danger" />
            <h3 className="text-sm font-semibold">Historical Disruptions ({disruptions.length})</h3>
          </div>
          {disruptions.length === 0 ? <p className="text-xs text-slate-500">No historical disruptions recorded.</p> : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto">
              {disruptions.map((dis: any) => (
                <div key={dis.id} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{dis.disruption_type}</span>
                    <Badge label={dis.severity} variant={riskVariant(dis.severity)} />
                  </div>
                  <p className="text-slate-600 dark:text-slate-400 mt-1">{dis.description}</p>
                  <div className="text-[11px] text-slate-400 mt-1">Start: {dis.start_date} • Duration: {dis.duration_days} days</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
