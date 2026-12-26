from typing import Any, Dict, List, Optional
import networkx as nx
from sqlalchemy.orm import Session

from app.models.intelligence import SupplierRiskScore
from app.models.relationship import SupplierRelationship
from app.models.supplier import Supplier


class SupplyChainGraphAnalyzer:
    """Builds and analyzes the multi-tier supplier dependency graph using NetworkX."""

    def __init__(self, db: Session, tier_filter: Optional[str] = None, material_category: Optional[str] = None):
        self.db = db
        self.tier_filter = tier_filter
        self.material_category = material_category
        self.graph = nx.DiGraph()
        self.suppliers_by_id: Dict[int, Supplier] = {}
        self.risk_by_supplier: Dict[int, SupplierRiskScore] = {}
        self._load_graph()

    def _load_graph(self) -> None:
        suppliers = self.db.query(Supplier).all()
        for s in suppliers:
            self.suppliers_by_id[s.id] = s

        # Latest risk score per supplier
        risk_rows = (
            self.db.query(SupplierRiskScore)
            .order_by(SupplierRiskScore.calculated_at.desc())
            .all()
        )
        for r in risk_rows:
            if r.supplier_id not in self.risk_by_supplier:
                self.risk_by_supplier[r.supplier_id] = r

        rel_query = self.db.query(SupplierRelationship)
        if self.material_category:
            rel_query = rel_query.filter(SupplierRelationship.material_category == self.material_category)
        relationships = rel_query.all()

        # Determine which suppliers to include
        included_ids = set()
        if self.tier_filter:
            for sid, s in self.suppliers_by_id.items():
                if s.tier == self.tier_filter:
                    included_ids.add(sid)
            # Also include direct neighbors so edges are meaningful
            for rel in relationships:
                if rel.source_supplier_id in included_ids or rel.target_supplier_id in included_ids:
                    included_ids.add(rel.source_supplier_id)
                    included_ids.add(rel.target_supplier_id)
        elif self.material_category:
            for rel in relationships:
                included_ids.add(rel.source_supplier_id)
                included_ids.add(rel.target_supplier_id)
        else:
            included_ids = set(self.suppliers_by_id.keys())

        for sid in included_ids:
            s = self.suppliers_by_id.get(sid)
            if not s:
                continue
            risk = self.risk_by_supplier.get(sid)
            self.graph.add_node(
                sid,
                supplier_code=s.supplier_code,
                supplier_name=s.supplier_name,
                company_name=s.company_name,
                tier=s.tier,
                industry=s.industry,
                category=s.supplier_category,
                material_supplied=s.material_supplied,
                country=s.country,
                delivery_reliability=s.delivery_reliability,
                status=s.supplier_status,
                data_source=s.data_source,
                risk_score=round(risk.overall_score, 2) if risk else 0.0,
                risk_category=risk.risk_category if risk else "Low Risk",
            )

        for rel in relationships:
            if rel.source_supplier_id in self.graph and rel.target_supplier_id in self.graph:
                self.graph.add_edge(
                    rel.source_supplier_id,
                    rel.target_supplier_id,
                    id=rel.id,
                    relationship_type=rel.relationship_type,
                    material_category=rel.material_category,
                    dependency_strength=rel.dependency_strength,
                    is_single_source=rel.is_single_source,
                    lead_time_days=rel.lead_time_days,
                    data_source=rel.data_source,
                )

    def compute_metrics(self) -> Dict[str, Any]:
        if self.graph.number_of_nodes() == 0:
            return {
                "degree_centrality": {},
                "in_degree": {},
                "out_degree": {},
                "betweenness_centrality": {},
                "pagerank": {},
                "connected_components_count": 0,
                "single_source_nodes": [],
                "common_upstream_suppliers": [],
            }

        degree_cent = nx.degree_centrality(self.graph)
        betweenness_cent = nx.betweenness_centrality(self.graph, normalized=True)
        try:
            pagerank = nx.pagerank(self.graph, alpha=0.85)
        except Exception:
            pagerank = {n: 1.0 / self.graph.number_of_nodes() for n in self.graph.nodes()}

        weak_components = list(nx.weakly_connected_components(self.graph))

        # Single-source dependencies: target nodes with in_degree == 1 (or edge marked is_single_source)
        single_source_targets = set()
        for node in self.graph.nodes():
            in_edges = list(self.graph.in_edges(node, data=True))
            if len(in_edges) == 1:
                single_source_targets.add(node)
            elif any(d.get("is_single_source") for _, _, d in in_edges):
                single_source_targets.add(node)

        # Common upstream suppliers: suppliers that feed >= 3 downstream nodes
        common_upstream = []
        for node in self.graph.nodes():
            out_deg = self.graph.out_degree(node)
            if out_deg >= 3:
                descendants = len(nx.descendants(self.graph, node))
                common_upstream.append(
                    {
                        "supplier_id": node,
                        "supplier_name": self.graph.nodes[node]["supplier_name"],
                        "tier": self.graph.nodes[node]["tier"],
                        "direct_downstream_count": out_deg,
                        "total_downstream_impact": descendants,
                    }
                )
        common_upstream.sort(key=lambda x: x["total_downstream_impact"], reverse=True)

        return {
            "degree_centrality": degree_cent,
            "in_degree": dict(self.graph.in_degree()),
            "out_degree": dict(self.graph.out_degree()),
            "betweenness_centrality": betweenness_cent,
            "pagerank": pagerank,
            "connected_components_count": len(weak_components),
            "single_source_nodes": list(single_source_targets),
            "common_upstream_suppliers": common_upstream[:20],
        }

    def get_network_payload(self) -> Dict[str, Any]:
        metrics = self.compute_metrics()
        nodes = []
        for node_id, attrs in self.graph.nodes(data=True):
            deg = metrics["degree_centrality"].get(node_id, 0.0)
            bet = metrics["betweenness_centrality"].get(node_id, 0.0)
            pr = metrics["pagerank"].get(node_id, 0.0)
            out_deg = metrics["out_degree"].get(node_id, 0)
            in_deg = metrics["in_degree"].get(node_id, 0)
            is_single_source = node_id in metrics["single_source_nodes"]

            # Dependency risk score combines structural centrality + downstream fan-out + inherent risk
            structural_score = min(100.0, (deg * 180.0) + (bet * 250.0) + (out_deg * 6.0))
            dep_risk_score = round(0.6 * structural_score + 0.4 * attrs.get("risk_score", 0.0), 2)

            nodes.append(
                {
                    "id": str(node_id),
                    "supplier_id": node_id,
                    **attrs,
                    "in_degree": in_deg,
                    "out_degree": out_deg,
                    "degree_centrality": round(deg, 4),
                    "betweenness_centrality": round(bet, 4),
                    "pagerank": round(pr, 5),
                    "is_single_source_dependent": is_single_source,
                    "is_critical_hub": out_deg >= 3 or bet >= 0.03,
                    "dependency_risk_score": dep_risk_score,
                }
            )

        edges = []
        for u, v, attrs in self.graph.edges(data=True):
            edges.append(
                {
                    "id": f"e-{u}-{v}",
                    "source": str(u),
                    "target": str(v),
                    "source_id": u,
                    "target_id": v,
                    **attrs,
                }
            )

        return {
            "nodes": nodes,
            "edges": edges,
            "summary": {
                "total_nodes": self.graph.number_of_nodes(),
                "total_edges": self.graph.number_of_edges(),
                "connected_components": metrics["connected_components_count"],
                "single_source_count": len(metrics["single_source_nodes"]),
                "common_upstream_suppliers": metrics["common_upstream_suppliers"],
            },
        }

    def get_critical_suppliers(self, limit: int = 20) -> List[Dict[str, Any]]:
        payload = self.get_network_payload()
        nodes = payload["nodes"]
        nodes.sort(key=lambda n: (n["dependency_risk_score"], n["out_degree"]), reverse=True)
        return nodes[:limit]

    def get_supplier_dependencies(self, supplier_id: int) -> Dict[str, Any]:
        if supplier_id not in self.graph:
            return {
                "supplier_id": supplier_id,
                "found": False,
                "upstream": [],
                "downstream": [],
                "ancestors_count": 0,
                "descendants_count": 0,
                "metrics": {},
            }

        metrics = self.compute_metrics()
        upstream_ids = list(self.graph.predecessors(supplier_id))
        downstream_ids = list(self.graph.successors(supplier_id))
        ancestors = nx.ancestors(self.graph, supplier_id)
        descendants = nx.descendants(self.graph, supplier_id)

        def serialize_node(nid: int) -> Dict[str, Any]:
            attrs = self.graph.nodes[nid]
            return {"supplier_id": nid, **attrs}

        return {
            "supplier_id": supplier_id,
            "found": True,
            "node": serialize_node(supplier_id),
            "upstream": [serialize_node(u) for u in upstream_ids],
            "downstream": [serialize_node(d) for d in downstream_ids],
            "ancestors_count": len(ancestors),
            "descendants_count": len(descendants),
            "metrics": {
                "degree_centrality": round(metrics["degree_centrality"].get(supplier_id, 0.0), 4),
                "betweenness_centrality": round(metrics["betweenness_centrality"].get(supplier_id, 0.0), 4),
                "pagerank": round(metrics["pagerank"].get(supplier_id, 0.0), 5),
                "in_degree": metrics["in_degree"].get(supplier_id, 0),
                "out_degree": metrics["out_degree"].get(supplier_id, 0),
                "is_single_source_dependent": supplier_id in metrics["single_source_nodes"],
            },
        }

    def shortest_path(self, source_id: int, target_id: int) -> Dict[str, Any]:
        if source_id not in self.graph or target_id not in self.graph:
            return {"found": False, "path": [], "length": 0}
        try:
            path = nx.shortest_path(self.graph, source=source_id, target=target_id)
            return {
                "found": True,
                "length": len(path) - 1,
                "path": [
                    {"supplier_id": nid, "supplier_name": self.graph.nodes[nid]["supplier_name"], "tier": self.graph.nodes[nid]["tier"]}
                    for nid in path
                ],
            }
        except nx.NetworkXNoPath:
            return {"found": False, "path": [], "length": 0}
