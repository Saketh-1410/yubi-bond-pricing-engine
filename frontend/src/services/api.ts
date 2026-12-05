import axios from 'axios';
import type {
  PriceRequest, PriceResult, BatchPriceRequest, BatchPriceResponse,
  ScenarioResponse, BondTermSheet, MarketData, YieldCurveData,
  AnalyticsSummary, SystemInfo, BenchmarkResult, TestResult,
  ElasticityResponse,
} from '../types';

const client = axios.create({
  baseURL: '/api',
  timeout: 120000,
  headers: { 'Content-Type': 'application/json' },
});

client.interceptors.response.use(
  r => r,
  err => {
    const msg = err.response?.data?.detail || err.message || 'Unknown error';
    return Promise.reject(new Error(typeof msg === 'string' ? msg : JSON.stringify(msg)));
  }
);

// --- Health ---
export const checkHealth = () => client.get('/health').then(r => r.data);

// --- Pricing ---
export const priceBond = (req: PriceRequest): Promise<PriceResult> =>
  client.post('/pricing/price', req).then(r => r.data);

export const priceBatch = (req: BatchPriceRequest): Promise<BatchPriceResponse> =>
  client.post('/pricing/batch', req).then(r => r.data);

// --- Market Data ---
function normalizePoints(points: { tenor_years: number; yield_rate: number }[]): Record<string, number> {
  const rates: Record<string, number> = {};
  for (const p of points) {
    const label = p.tenor_years < 1
      ? `${Math.round(p.tenor_years * 12)}M`
      : `${p.tenor_years}Y`;
    rates[label] = p.yield_rate;
  }
  return rates;
}

export const getLatestCurve = (): Promise<YieldCurveData> =>
  client.get('/market-data/latest').then(r => ({
    date: r.data.date,
    rates: normalizePoints(r.data.points ?? []),
    points: r.data.points,
  }));

export const getAvailableDates = (): Promise<string[]> =>
  client.get('/market-data/available-dates').then(r => r.data.dates ?? []);

export const getYieldCurve = (date?: string): Promise<YieldCurveData> =>
  client.get('/market-data/yield-curve', { params: date ? { date } : {} }).then(r => ({
    date: r.data.requested_date ?? date ?? '',
    rates: normalizePoints(r.data.points ?? []),
    points: r.data.points,
  }));

// --- Analytics ---
export const getAnalyticsSummary = (): Promise<AnalyticsSummary> =>
  client.get('/analytics/summary').then(r => {
    const d = r.data;
    return {
      total_priced: d.total_bonds_priced ?? d.total_priced ?? 0,
      total_errors: d.total_errors ?? 0,
      last_ytm: d.last_ytm ?? null,
      last_price: d.last_clean_price ?? d.last_price ?? null,
      uptime_seconds: d.uptime_seconds ?? 0,
      pricing_engine_status: d.pricing_engine_status ?? 'unknown',
      recent_activity: d.recent_activity ?? [],
    };
  });

export const runScenario = (
  bond: BondTermSheet,
  market_data: MarketData,
  yield_shocks: number[],
): Promise<ScenarioResponse> =>
  client.post('/analytics/scenario', { bond, market_data, yield_shocks }).then(r => r.data);

export const computeElasticity = (
  bond: BondTermSheet,
  market_data: MarketData,
  demand_beta = 1.5,
  price_range_pct = 10.0,
): Promise<ElasticityResponse> =>
  client.post('/analytics/elasticity', { bond, market_data, demand_beta, price_range_pct }).then(r => r.data);

// --- System ---
export const getSystemInfo = (): Promise<SystemInfo> =>
  client.get('/system/info').then(r => r.data);

export const getBenchmark = (): Promise<BenchmarkResult> =>
  client.get('/system/benchmark').then(r => r.data);

export const getTestResults = (): Promise<TestResult> =>
  client.get('/system/test-results').then(r => r.data);

// --- Helper: build a flat MarketData from a single YTM ---
export function flatMarketData(valuation_date: string, ytm: number): MarketData {
  return {
    valuation_date,
    yield_curve: [
      { tenor_years: 0.25, yield_rate: ytm },
      { tenor_years: 1,    yield_rate: ytm },
      { tenor_years: 2,    yield_rate: ytm },
      { tenor_years: 5,    yield_rate: ytm },
      { tenor_years: 10,   yield_rate: ytm },
      { tenor_years: 30,   yield_rate: ytm },
    ],
    base_currency: 'USD',
  };
}
