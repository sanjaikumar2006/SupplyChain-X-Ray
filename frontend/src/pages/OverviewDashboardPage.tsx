import React, { useCallback, useEffect, useState } from "react";
import {
  Building2,
  CheckCircle2,
  ShieldAlert,
  Network,
  Clock,
  BrainCircuit,
  Bell,
  Filter,
  RotateCcw,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
  AreaChart,
  Area,
  Legend,
} from "recharts";
import { apiGet, apiPost } from "../services/api";
import type { OverviewData } from "../types";
import { LoadingState, ErrorBanner } from "../components/ui/StateViews";
import { Badge } from "../components/ui/Badge";
import { useToast } from "../hooks/useToast";

const RISK_COLORS: Record<string, string> = {
  "Low Risk": "#16A34A",
  "Medium Risk": "#F59E0B",
  "High Risk": "#EA580C",
  "Critical Risk": "#EF4444",
};

export const OverviewDashboardPage: React.FC = () => {
  const { addToast } = useToast();
  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [industry, setIndustry] = useState("");
  const [category, setCategory] = useState("");
  const [country, setCountry] = useState("");
  const [riskLevel, setRiskLevel] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const fetchOverview = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiGet<OverviewData>("/analytics/overview", {
        industry,
        category,
        country,
        risk_level: riskLevel,
        start_date: startDate,
        end_date: endDate,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, [industry, category, country, riskLevel, startDate, endDate]);

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  const handleResolveAlert = async (id: number) => {
    try {
      await apiPost(`/analytics/alerts/${id}/resolve`);
      addToast("Alert resolved", "success");
      fetchOverview();
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to resolve alert", "error");
    }
  };

  const resetFilters = () => {
    setIndustry("");
    setCategory("");
    setCountry("");
    setRiskLevel("");
    setStartDate("");
    setEndDate("");
  };

  if (loading && !data) return <LoadingState message="Calculating supply chain intelligence..." />;
  if (error) return <ErrorBanner message={error} onRetry={fetchOverview} />;
  if (!data) return null;

  const { kpis, charts, recent_alerts, filter_options, data_source_summary } = data;

  const kpiCards = [
    { label: "Total Suppliers", value: kpis.total_suppliers, icon: Building2, color: "text-royal bg-blue-50 dark:bg-blue-950/50" },
    { label: "Active Suppliers", value: kpis.active_suppliers, icon: CheckCircle2, color: "text-success bg-green-50 dark:bg-green-950/50" },
    { label: "High-Risk Suppliers", value: kpis.high_risk_suppliers, icon: ShieldAlert, color: "text-danger bg-red-50 dark:bg-red-950/50" },
    { label: "Critical Dependencies", value: kpis.critical_dependencies, icon: Network, color: "text-warning bg-amber-50 dark:bg-amber-950/50" },
    { label: "Avg Delivery Delay", value: `${kpis.avg_delivery_delay} d`, icon: Clock, color: "text-cyanaccent bg-cyan-50 dark:bg-cyan-950/50" },
    { label: "Predicted Disruptions", value: kpis.predicted_disruption_cases, icon: BrainCircuit, color: "text-purple-600 bg-purple-50 dark:bg-purple-950/50" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Supply Chain Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time dependency discovery, risk distribution, and ML disruption intelligence.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {Object.entries(data_source_summary).map(([src, count]) => (
            <Badge
              key={src}
              label={`${src}: ${count} suppliers`}
              variant={src === "synthetic" ? "synthetic" : "imported"}
            />
          ))}
        </div>
      </div>

      {/* Filters Bar */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 shadow-sm">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300 uppercase tracking-wider mb-3">
          <Filter className="w-3.5 h-3.5" />
          Intelligence Filters
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
          <select value={industry} onChange={(e) => setIndustry(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
            <option value="">All Industries</option>
            {filter_options.industries.map((i) => <option key={i} value={i}>{i}</option>)}
          </select>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
            <option value="">All Categories</option>
            {filter_options.categories.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select value={country} onChange={(e) => setCountry(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
            <option value="">All Locations</option>
            {filter_options.countries.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select value={riskLevel} onChange={(e) => setRiskLevel(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
            <option value="">All Risk Levels</option>
            <option value="Low Risk">Low Risk</option>
            <option value="Medium Risk">Medium Risk</option>
            <option value="High Risk">High Risk</option>
            <option value="Critical Risk">Critical Risk</option>
          </select>
          <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          <div className="flex gap-2">
            <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="flex-1 px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
            <button onClick={resetFilters} title="Reset Filters" className="px-2.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800">
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpiCards.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{k.label}</span>
                <div className={`p-2 rounded-lg ${k.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <div className="mt-3 text-2xl font-bold text-slate-900 dark:text-white">{k.value}</div>
            </div>
          );
        })}
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* A. Supplier Risk Distribution */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">A. Supplier Risk Distribution</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={charts.risk_distribution} dataKey="count" nameKey="category" cx="50%" cy="50%" innerRadius={55} outerRadius={90} paddingAngle={3}>
                  {charts.risk_distribution.map((entry) => (
                    <Cell key={entry.category} fill={RISK_COLORS[entry.category] || "#64748B"} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* B. Monthly Delivery Performance */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">B. Monthly Delivery Performance</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.monthly_delivery_performance}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="on_time" name="On-Time" stackId="a" fill="#16A34A" />
                <Bar dataKey="delayed" name="Delayed" stackId="a" fill="#F59E0B" />
                <Bar dataKey="failed" name="Failed" stackId="a" fill="#EF4444" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* C. Supplier Dependency Distribution */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">C. Supplier Dependency Distribution by Tier</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.dependency_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="tier" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Suppliers" fill="#2563EB" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* D. Supplier Performance Trends */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">D. Supplier On-Time Performance Trend (%)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.performance_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="on_time_rate" name="On-Time Rate (%)" stroke="#06B6D4" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 3 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* E. Material Category Risk Analysis */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">E. Material Category Risk Analysis</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.category_risk} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                <YAxis dataKey="category" type="category" width={130} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="avg_risk_score" name="Avg Risk Score" fill="#F59E0B" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* F. Disruption Trend Analysis */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">F. Disruption Trend Analysis</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.disruption_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area type="monotone" dataKey="disruptions" name="Disruptions" stroke="#EF4444" fill="#EF4444" fillOpacity={0.18} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Alerts */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Bell className="w-4 h-4 text-danger" />
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Recent Intelligence Alerts</h3>
          </div>
          <span className="text-xs text-slate-500">{recent_alerts.length} active alerts</span>
        </div>
        {recent_alerts.length === 0 ? (
          <p className="text-sm text-slate-500">No active alerts.</p>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {recent_alerts.map((a) => (
              <div key={a.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Badge label={a.severity} variant={a.severity === "Critical" ? "critical" : "high"} />
                    <span className="text-sm font-semibold text-slate-900 dark:text-white">{a.title}</span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">{a.message}</p>
                </div>
                <button
                  onClick={() => handleResolveAlert(a.id)}
                  className="px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 shrink-0"
                >
                  Mark Resolved
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
