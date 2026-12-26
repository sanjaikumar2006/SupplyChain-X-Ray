import React, { useCallback, useEffect, useState } from "react";
import { BrainCircuit, Play, Sparkles } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
import { apiGet, apiPost } from "../services/api";
import type { MLPredictionItem } from "../types";
import { Badge, riskVariant } from "../components/ui/Badge";
import { LoadingState, ErrorBanner } from "../components/ui/StateViews";
import { useToast } from "../hooks/useToast";

export const DisruptionPredictionPage: React.FC = () => {
  const { addToast } = useToast();
  const [evaluation, setEvaluation] = useState<any>(null);
  const [predictions, setPredictions] = useState<MLPredictionItem[]>([]);
  const [modelType, setModelType] = useState("RandomForest");
  const [loading, setLoading] = useState(true);
  const [training, setTraining] = useState(false);
  const [predicting, setPredicting] = useState(false);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ev, hist] = await Promise.all([
        apiGet("/predictions/evaluation"),
        apiGet<MLPredictionItem[]>("/predictions/history", { limit: 250 }),
      ]);
      setEvaluation(ev);
      setPredictions(hist);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load ML predictions");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleTrain = async () => {
    setTraining(true);
    try {
      const res = await apiPost<any>("/predictions/train", { model_type: modelType });
      setEvaluation(res);
      addToast(`Model training completed (${res.model_name})`, "success");
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Training failed", "error");
    } finally {
      setTraining(false);
    }
  };

  const handlePredict = async () => {
    setPredicting(true);
    try {
      const res = await apiPost<{ count: number }>("/predictions/predict", {});
      addToast(`Generated disruption predictions for ${res.count} suppliers`, "success");
      loadData();
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Prediction failed", "error");
    } finally {
      setPredicting(false);
    }
  };

  if (loading && !evaluation) return <LoadingState message="Loading ML evaluation & predictions..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadData} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">ML Disruption Prediction</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Stratified ML classification (Random Forest / XGBoost) with leakage-free features & real test-set evaluation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <select value={modelType} onChange={(e) => setModelType(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900">
            <option value="RandomForest">Random Forest Classifier</option>
            <option value="XGBoost">XGBoost Classifier</option>
          </select>
          <button onClick={handleTrain} disabled={training} className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-navy text-white text-xs font-semibold hover:bg-navy-light disabled:opacity-60">
            <BrainCircuit className="w-4 h-4" /> {training ? "Training..." : "Train & Evaluate"}
          </button>
          <button onClick={handlePredict} disabled={predicting} className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-royal text-white text-xs font-semibold hover:bg-blue-700 disabled:opacity-60">
            <Play className="w-4 h-4" /> {predicting ? "Predicting..." : "Run Predictions"}
          </button>
        </div>
      </div>

      {/* Model Evaluation Card */}
      {evaluation && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-cyanaccent" />
              <h2 className="text-sm font-semibold">Model Evaluation Report — {evaluation.model_name}</h2>
            </div>
            <Badge
              label={evaluation.is_baseline_fallback ? "Rule-Based Baseline" : `Trained (${evaluation.sample_count} samples)`}
              variant={evaluation.is_baseline_fallback ? "medium" : "low"}
            />
          </div>

          {evaluation.metrics ? (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="space-y-3">
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                  {[
                    { label: "Accuracy", val: evaluation.metrics.accuracy },
                    { label: "Precision", val: evaluation.metrics.precision },
                    { label: "Recall", val: evaluation.metrics.recall },
                    { label: "F1 Score", val: evaluation.metrics.f1_score },
                    { label: "ROC-AUC", val: evaluation.metrics.roc_auc },
                    { label: "CV F1 Mean", val: evaluation.cv_f1_mean ?? "N/A" },
                  ].map((m) => (
                    <div key={m.label} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                      <div className="text-slate-500 text-[11px]">{m.label}</div>
                      <div className="text-base font-bold mt-0.5">{typeof m.val === "number" ? `${(m.val * 100).toFixed(1)}%` : m.val}</div>
                    </div>
                  ))}
                </div>
                {evaluation.confusion_matrix && (
                  <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs">
                    <div className="font-semibold mb-1">Test-Set Confusion Matrix ({evaluation.test_count} held-out)</div>
                    <div className="grid grid-cols-2 gap-2 text-center">
                      <div className="p-2 rounded bg-white dark:bg-slate-900">TN: <strong>{evaluation.confusion_matrix[0]?.[0]}</strong></div>
                      <div className="p-2 rounded bg-white dark:bg-slate-900">FP: <strong>{evaluation.confusion_matrix[0]?.[1]}</strong></div>
                      <div className="p-2 rounded bg-white dark:bg-slate-900">FN: <strong>{evaluation.confusion_matrix[1]?.[0]}</strong></div>
                      <div className="p-2 rounded bg-white dark:bg-slate-900">TP: <strong>{evaluation.confusion_matrix[1]?.[1]}</strong></div>
                    </div>
                  </div>
                )}
              </div>

              {/* Feature Importances */}
              <div className="lg:col-span-2 h-64">
                <div className="text-xs font-semibold text-slate-500 mb-2">Top Contributing Features</div>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(evaluation.feature_importances || []).slice(0, 8)} layout="vertical" margin={{ left: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis dataKey="feature" type="category" width={150} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="importance" fill="#2563EB" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">{evaluation.message}</p>
          )}
        </div>
      )}

      {/* Predictions Table */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-semibold">Supplier Disruption Predictions ({predictions.length})</h3>
        </div>
        <div className="overflow-x-auto max-h-[480px]">
          <table className="w-full text-xs text-left">
            <thead className="sticky top-0 bg-slate-50 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="py-3 px-4">Supplier</th>
                <th className="py-3 px-4">Disruption Prob.</th>
                <th className="py-3 px-4">Predicted Risk</th>
                <th className="py-3 px-4">Confidence</th>
                <th className="py-3 px-4">Model</th>
                <th className="py-3 px-4">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {predictions.map((p) => (
                <tr key={`${p.supplier_id}-${p.predicted_at}`} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 px-4 font-semibold">{p.supplier_name} <span className="text-slate-400 font-normal">({p.supplier_code})</span></td>
                  <td className="py-2.5 px-4 font-bold">{(p.disruption_probability * 100).toFixed(1)}%</td>
                  <td className="py-2.5 px-4"><Badge label={p.predicted_risk_category} variant={riskVariant(p.predicted_risk_category)} /></td>
                  <td className="py-2.5 px-4">{(p.confidence * 100).toFixed(1)}%</td>
                  <td className="py-2.5 px-4">
                    <Badge label={p.is_baseline_fallback ? "Baseline" : p.model_name} variant={p.is_baseline_fallback ? "medium" : "info"} />
                  </td>
                  <td className="py-2.5 px-4 text-slate-500">{new Date(p.predicted_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
