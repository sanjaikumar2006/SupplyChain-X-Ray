import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  MarkerType,
  type Node,
  type Edge,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Network, AlertTriangle, Route, Info } from "lucide-react";
import { apiGet } from "../services/api";
import { Badge, riskVariant } from "../components/ui/Badge";
import { LoadingState, ErrorBanner } from "../components/ui/StateViews";

const TIER_X: Record<string, number> = {
  "Raw Material": 60,
  "Tier 3": 340,
  "Tier 2": 620,
  "Tier 1": 900,
  "Manufacturer": 1180,
};

const TIER_BG: Record<string, string> = {
  "Raw Material": "#0F172A",
  "Tier 3": "#1E293B",
  "Tier 2": "#1E3A8A",
  "Tier 1": "#2563EB",
  "Manufacturer": "#06B6D4",
};

export const DependencyNetworkPage: React.FC = () => {
  const [networkData, setNetworkData] = useState<any>(null);
  const [criticalData, setCriticalData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [tierFilter, setTierFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<any>(null);

  const [pathSource, setPathSource] = useState("");
  const [pathTarget, setPathTarget] = useState("");
  const [pathResult, setPathResult] = useState<any>(null);

  const fetchNetwork = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [net, crit] = await Promise.all([
        apiGet("/dependencies/network", { tier: tierFilter, material_category: categoryFilter }),
        apiGet("/dependencies/critical", { limit: 15 }),
      ]);
      setNetworkData(net);
      setCriticalData(crit);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dependency network");
    } finally {
      setLoading(false);
    }
  }, [tierFilter, categoryFilter]);

  useEffect(() => {
    fetchNetwork();
  }, [fetchNetwork]);

  const handleNodeClick = async (_: any, node: Node) => {
    setSelectedNodeId(node.id);
    try {
      const detail = await apiGet(`/dependencies/${node.id}`);
      setSelectedDetail(detail);
    } catch {
      setSelectedDetail(null);
    }
  };

  const handleShortestPath = async () => {
    if (!pathSource || !pathTarget) return;
    try {
      const res = await apiGet("/dependencies/shortest-path", {
        source_id: pathSource,
        target_id: pathTarget,
      });
      setPathResult(res);
    } catch {
      setPathResult(null);
    }
  };

  // Build React Flow nodes & edges (cap visual canvas to top 90 most connected nodes for crispness)
  const { rfNodes, rfEdges, connectedSet } = useMemo(() => {
    if (!networkData) return { rfNodes: [], rfEdges: [], connectedSet: new Set<string>() };

    const rawNodes = [...networkData.nodes]
      .sort((a: any, b: any) => (b.in_degree + b.out_degree) - (a.in_degree + a.out_degree))
      .slice(0, 90);
    const allowedIds = new Set(rawNodes.map((n: any) => n.id));

    const conn = new Set<string>();
    if (selectedNodeId) {
      conn.add(selectedNodeId);
      networkData.edges.forEach((e: any) => {
        if (e.source === selectedNodeId) conn.add(e.target);
        if (e.target === selectedNodeId) conn.add(e.source);
      });
    }

    const tierCounters: Record<string, number> = {};
    const nodes: Node[] = rawNodes.map((n: any) => {
      const idx = tierCounters[n.tier] || 0;
      tierCounters[n.tier] = idx + 1;
      const isHighlighted = !selectedNodeId || conn.has(n.id);
      const borderColor = n.is_critical_hub
        ? "#EF4444"
        : n.is_single_source_dependent
        ? "#F59E0B"
        : "#475569";

      return {
        id: n.id,
        position: { x: (TIER_X[n.tier] ?? 500) + (idx % 2) * 35, y: 40 + idx * 72 },
        data: {
          label: (
            <div className="text-left leading-tight">
              <div className="font-semibold text-[11px] truncate max-w-[140px]">{n.supplier_name}</div>
              <div className="text-[9px] opacity-80">{n.tier} • Risk {n.risk_score}</div>
            </div>
          ),
        },
        style: {
          background: TIER_BG[n.tier] || "#1E293B",
          color: "#FFFFFF",
          border: `2px solid ${n.id === selectedNodeId ? "#06B6D4" : borderColor}`,
          borderRadius: 8,
          padding: "6px 10px",
          width: 170,
          opacity: isHighlighted ? 1 : 0.25,
          fontSize: 11,
        },
      };
    });

    const edges: Edge[] = networkData.edges
      .filter((e: any) => allowedIds.has(e.source) && allowedIds.has(e.target))
      .map((e: any) => {
        const active = !selectedNodeId || (e.source === selectedNodeId || e.target === selectedNodeId);
        return {
          id: e.id,
          source: e.source,
          target: e.target,
          animated: e.is_single_source,
          markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color: e.is_single_source ? "#EF4444" : "#64748B" },
          style: {
            stroke: e.is_single_source ? "#EF4444" : active ? "#2563EB" : "#CBD5E1",
            strokeWidth: active && selectedNodeId ? 2 : 1.2,
            opacity: active ? 0.85 : 0.15,
          },
        };
      });

    return { rfNodes: nodes, rfEdges: edges, connectedSet: conn };
  }, [networkData, selectedNodeId]);

  if (loading && !networkData) return <LoadingState message="Analyzing multi-tier supplier graph..." />;
  if (error) return <ErrorBanner message={error} onRetry={fetchNetwork} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Supplier Dependency Network</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Multi-tier graph discovery powered by NetworkX (Betweenness, PageRank, Single-Source & Hub Detection).
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select value={tierFilter} onChange={(e) => setTierFilter(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900">
            <option value="">All Tiers</option>
            <option value="Manufacturer">Manufacturer</option>
            <option value="Tier 1">Tier 1</option>
            <option value="Tier 2">Tier 2</option>
            <option value="Tier 3">Tier 3</option>
            <option value="Raw Material">Raw Material</option>
          </select>
          <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)} className="px-3 py-2 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900">
            <option value="">All Material Categories</option>
            <option value="Semiconductors & ICs">Semiconductors & ICs</option>
            <option value="Precision Metals">Precision Metals</option>
            <option value="Polymers & Resins">Polymers & Resins</option>
            <option value="Battery & Power">Battery & Power</option>
            <option value="Sensors & Optics">Sensors & Optics</option>
          </select>
        </div>
      </div>

      {/* Graph Summary KPIs */}
      {networkData?.summary && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-500">Total Graph Nodes</div>
            <div className="text-xl font-bold mt-1">{networkData.summary.total_nodes}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-500">Supply Edges</div>
            <div className="text-xl font-bold mt-1">{networkData.summary.total_edges}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-500">Single-Source Dependents</div>
            <div className="text-xl font-bold text-warning mt-1">{networkData.summary.single_source_count}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-500">Connected Components</div>
            <div className="text-xl font-bold text-cyanaccent mt-1">{networkData.summary.connected_components}</div>
          </div>
        </div>
      )}

      {/* Interactive Graph + Side Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-sm">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2 font-semibold">
              <Network className="w-4 h-4 text-royal" />
              Interactive Multi-Tier Supply Graph (Top 90 Connected Nodes)
            </div>
            <div className="flex items-center gap-3 text-[11px] text-slate-500">
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block" /> Critical Hub</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-amber-500 inline-block" /> Single-Source</span>
              {selectedNodeId && (
                <button onClick={() => { setSelectedNodeId(null); setSelectedDetail(null); }} className="text-royal font-semibold hover:underline">
                  Clear Selection ({connectedSet.size - 1} neighbors)
                </button>
              )}
            </div>
          </div>
          <div className="h-[520px] w-full bg-slate-50 dark:bg-slate-950">
            <ReactFlow
              nodes={rfNodes}
              edges={rfEdges}
              onNodeClick={handleNodeClick}
              fitView
              minZoom={0.2}
              maxZoom={2}
            >
              <Background gap={18} size={1} />
              <Controls />
              <MiniMap nodeStrokeWidth={2} />
            </ReactFlow>
          </div>
        </div>

        {/* Node Inspector + Shortest Path */}
        <div className="space-y-5">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
            <div className="flex items-center gap-2 text-sm font-semibold mb-3">
              <Info className="w-4 h-4 text-cyanaccent" /> Node Dependency Inspector
            </div>
            {selectedDetail?.found ? (
              <div className="space-y-3 text-xs">
                <div>
                  <div className="font-bold text-sm text-slate-900 dark:text-white">{selectedDetail.node.supplier_name}</div>
                  <div className="text-slate-500">{selectedDetail.node.supplier_code} • {selectedDetail.node.tier} • {selectedDetail.node.country}</div>
                </div>
                <div className="grid grid-cols-2 gap-2 p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                  <div><span className="text-slate-500">Betweenness:</span> <strong>{selectedDetail.metrics.betweenness_centrality}</strong></div>
                  <div><span className="text-slate-500">PageRank:</span> <strong>{selectedDetail.metrics.pagerank}</strong></div>
                  <div><span className="text-slate-500">Upstream:</span> <strong>{selectedDetail.upstream.length}</strong></div>
                  <div><span className="text-slate-500">Downstream:</span> <strong>{selectedDetail.downstream.length}</strong></div>
                </div>
                <div>
                  <div className="font-semibold text-slate-700 dark:text-slate-300 mb-1">Total Downstream Impact: {selectedDetail.descendants_count} suppliers</div>
                  <div className="text-slate-500">Single-Source Dependent: {selectedDetail.metrics.is_single_source_dependent ? "Yes" : "No"}</div>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500">Click any supplier node in the graph to inspect its upstream/downstream dependencies and centrality metrics.</p>
            )}
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Route className="w-4 h-4 text-royal" /> Dependency Path Finder
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <select value={pathSource} onChange={(e) => setPathSource(e.target.value)} className="px-2.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                <option value="">Source Node</option>
                {networkData?.nodes.slice(0, 60).map((n: any) => (
                  <option key={n.id} value={n.id}>{n.supplier_name}</option>
                ))}
              </select>
              <select value={pathTarget} onChange={(e) => setPathTarget(e.target.value)} className="px-2.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                <option value="">Target Node</option>
                {networkData?.nodes.slice(0, 60).map((n: any) => (
                  <option key={n.id} value={n.id}>{n.supplier_name}</option>
                ))}
              </select>
            </div>
            <button onClick={handleShortestPath} className="w-full py-2 rounded-lg bg-royal text-white text-xs font-semibold hover:bg-blue-700">
              Find Shortest Supply Path
            </button>
            {pathResult && (
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 text-xs">
                {pathResult.found ? (
                  <div className="space-y-1">
                    <div className="font-semibold text-success">Path found ({pathResult.length} hops):</div>
                    <div className="text-slate-600 dark:text-slate-300">
                      {pathResult.path.map((p: any) => `${p.supplier_name} (${p.tier})`).join(" → ")}
                    </div>
                  </div>
                ) : (
                  <div className="text-slate-500">No directed supply path between selected nodes.</div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Critical Dependency Nodes Table */}
      {criticalData?.critical_suppliers && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-4">
            <AlertTriangle className="w-4 h-4 text-danger" />
            <h3 className="text-sm font-semibold">Critical Upstream & High-Centrality Suppliers</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 uppercase text-[11px]">
                  <th className="py-2.5 px-3">Supplier</th>
                  <th className="py-2.5 px-3">Tier</th>
                  <th className="py-2.5 px-3">Out-Degree</th>
                  <th className="py-2.5 px-3">Betweenness</th>
                  <th className="py-2.5 px-3">PageRank</th>
                  <th className="py-2.5 px-3">Dep. Risk Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {criticalData.critical_suppliers.map((c: any) => (
                  <tr key={c.supplier_id}>
                    <td className="py-2.5 px-3 font-semibold">{c.supplier_name}</td>
                    <td className="py-2.5 px-3"><Badge label={c.tier} variant="info" /></td>
                    <td className="py-2.5 px-3">{c.out_degree}</td>
                    <td className="py-2.5 px-3">{c.betweenness_centrality}</td>
                    <td className="py-2.5 px-3">{c.pagerank}</td>
                    <td className="py-2.5 px-3">
                      <Badge label={`${c.dependency_risk_score}/100`} variant={riskVariant(c.risk_category)} />
                    </td>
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
