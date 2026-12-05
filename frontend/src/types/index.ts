// Matches backend Pydantic models exactly

export interface YieldCurvePoint {
  tenor_years: number;
  yield_rate: number;
}

export interface MarketData {
  valuation_date: string;
  yield_curve: YieldCurvePoint[];
  base_currency?: string;
}

export interface BondTermSheet {
  isin: string;
  bond_type: string;         // "fixed_rate" | "zero_coupon" | "floating_rate" | "amortizing"
  face_value: number;
  coupon_rate: number;
  issue_date: string;
  maturity_date: string;
  first_coupon_date?: string;
  coupon_frequency: number;  // 1 | 2 | 4 | 12
  day_count: string;         // "ACT/ACT ICMA" | "ACT/ACT ISDA" | "ACT/360" | "ACT/365" | "30/360" | "30E/360"
  settlement_days?: number;
}

export interface CashFlow {
  date: string;
  coupon: number;
  principal: number;
  total: number;
  discount_factor: number;
  present_value: number;
}

export interface PriceResult {
  isin: string;
  valuation_date: string;
  settlement_date: string;
  clean_price: number;
  dirty_price: number;
  accrued_interest: number;
  yield_to_maturity: number;
  macaulay_duration: number;
  modified_duration: number;
  dv01: number;
  convexity: number;
  cash_flows: CashFlow[];
  pricing_method: string;
  warnings: string[];
}

export interface PriceRequest {
  bond: BondTermSheet;
  market_data: MarketData;
  settlement_date?: string;
  yield_override?: number;
  target_price?: number;
}

export interface BatchPriceRequest {
  requests: PriceRequest[];
}

export interface BatchPriceResponse {
  results: PriceResult[];
  errors: Record<string, string>;
  total_priced: number;
  total_errors: number;
  elapsed_ms: number;
}

// Analytics summary from /analytics/summary
export interface AnalyticsSummary {
  total_priced: number;    // mapped from total_bonds_priced
  total_errors: number;
  last_ytm: number | null;
  last_price: number | null; // mapped from last_clean_price
  uptime_seconds: number;
  pricing_engine_status: string;
  recent_activity: any[];
}

// Scenario result from /analytics/scenario
export interface ScenarioResult {
  shock_bp: number;
  shock: number;
  base_ytm: number;
  shocked_ytm: number;
  base_price: number;
  approx_price: number;
  approx_dp: number;
  exact_price: number | null;
  exact_dp: number | null;
  approx_error_pct: number | null;
}

export interface ScenarioResponse {
  base_isin: string;
  base_ytm: number;
  base_clean_price: number;
  base_dirty_price: number;
  modified_duration: number;
  convexity: number;
  scenarios: ScenarioResult[];
}

// Yield curve data from /market-data/*
export interface YieldCurveData {
  date: string;
  rates: Record<string, number>;
  points?: Array<{ tenor_years: number; yield_rate: number }>;
}

// System info from /system/info
export interface SystemInfo {
  python_version: string;
  platform: string;
  numpy_version: string;
  scipy_version: string;
  pandas_version: string;
  uptime_seconds: number;
  api_version: string;
  csv_data: { path: string; exists: boolean; size_mb: number };
}

// Benchmark from /system/benchmark
export interface BenchmarkResult {
  n_trials: number;
  avg_ms: number;
  min_ms: number;
  max_ms: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  throughput_per_sec: number;
  latency_buckets: number[];
}

// Elasticity from /analytics/elasticity
export interface ElasticityPoint {
  clean_price: number;
  ytm: number;
  modelled_demand: number;
  price_elasticity_of_demand: number;
  yield_elasticity_of_price: number;
}

export interface ElasticityResponse {
  isin: string;
  base_ytm: number;
  base_clean_price: number;
  base_modified_duration: number;
  base_convexity: number;
  yield_elasticity_of_price: number;
  demand_model: string;
  demand_beta: number;
  floor_rate: number;
  assumptions: string[];
  demand_curve: ElasticityPoint[];
}

// Test results from /system/test-results
export interface TestResult {
  tests: Array<{ name: string; status: string; category: string }>;
  categories: Record<string, any[]>;
  summary: string;
  total: number;
  passed: number;
  failed: number;
  return_code: number;
}

// Elasticity from /analytics/elasticity
export interface ElasticityPoint {
  clean_price: number;
  ytm: number;
  modelled_demand: number;
  price_elasticity_of_demand: number;
  yield_elasticity_of_price: number;
}

export interface ElasticityResponse {
  isin: string;
  base_ytm: number;
  base_clean_price: number;
  base_modified_duration: number;
  base_convexity: number;
  yield_elasticity_of_price: number;
  demand_model: string;
  demand_beta: number;
  floor_rate: number;
  assumptions: string[];
  demand_curve: ElasticityPoint[];
}
