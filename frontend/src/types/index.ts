export interface User {
  id: number;
  email: string;
  full_name: string;
  role: "admin" | "analyst" | string;
  is_active: boolean;
  organization_id?: number | null;
  created_at: string;
}

export interface Supplier {
  id: number;
  supplier_code: string;
  supplier_name: string;
  company_name: string;
  tier: string;
  industry: string;
  supplier_category: string;
  material_supplied: string;
  country: string;
  state: string;
  city: string;
  contact_email: string;
  contact_number: string;
  delivery_reliability: number;
  avg_delivery_time: number;
  historical_delay_count: number;
  order_volume: number;
  quality_rejection_rate: number;
  order_fulfillment_rate: number;
  unit_cost_index?: number | null;
  available_capacity_pct?: number | null;
  supplier_status: string;
  data_source: string;
  notes?: string | null;
  created_at: string;
  updated_at: string;
  latest_risk_score?: number | null;
  latest_risk_category?: string | null;
}

export interface PaginatedSuppliers {
  items: Supplier[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface OverviewData {
  kpis: {
    total_suppliers: number;
    active_suppliers: number;
    high_risk_suppliers: number;
    critical_dependencies: number;
    avg_delivery_delay: number;
    predicted_disruption_cases: number;
  };
  charts: {
    risk_distribution: { category: string; count: number }[];
    monthly_delivery_performance: { month: string; on_time: number; delayed: number; failed: number }[];
    dependency_distribution: { tier: string; count: number }[];
    performance_trends: { month: string; on_time_rate: number; total_deliveries: number }[];
    category_risk: { category: string; avg_risk_score: number; supplier_count: number }[];
    disruption_trends: { month: string; disruptions: number }[];
  };
  recent_alerts: {
    id: number;
    supplier_id: number | null;
    alert_type: string;
    severity: string;
    title: string;
    message: string;
    created_at: string;
  }[];
  filter_options: {
    industries: string[];
    categories: string[];
    countries: string[];
  };
  data_source_summary: Record<string, number>;
}

export interface RiskConfig {
  id: number;
  name: string;
  delivery_reliability_weight: number;
  historical_disruption_weight: number;
  dependency_concentration_weight: number;
  geographic_concentration_weight: number;
  material_criticality_weight: number;
  supplier_performance_weight: number;
}

export interface SupplierRisk {
  supplier_id: number;
  supplier_code: string;
  supplier_name: string;
  country: string;
  industry: string;
  tier: string;
  data_source: string;
  overall_score: number;
  risk_category: string;
  delivery_reliability_score: number;
  historical_disruption_score: number;
  dependency_concentration_score: number;
  geographic_concentration_score: number;
  material_criticality_score: number;
  supplier_performance_score: number;
  explanation: string;
  mitigation_actions: string[];
  scoring_method: string;
  calculated_at?: string;
}

export interface MLPredictionItem {
  id?: number;
  supplier_id: number;
  supplier_code: string;
  supplier_name: string;
  country?: string;
  tier?: string;
  data_source?: string;
  model_name: string;
  disruption_probability: number;
  predicted_risk_category: string;
  confidence: number;
  contributing_features: { feature: string; importance: number; value?: number | null }[];
  is_baseline_fallback: boolean;
  predicted_at: string;
}
