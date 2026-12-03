import React, { useState } from 'react';
import { priceBatch, flatMarketData } from '../services/api';
import type { BatchPriceResponse } from '../types';

const TODAY = '2024-06-01';

const SAMPLE_REQUESTS = [
  { bond: { isin: 'US912828ZT64', face_value: 1000, coupon_rate: 0.05, issue_date: '2024-01-01', maturity_date: '2034-01-01', coupon_frequency: 2, day_count: 'ACT/ACT ICMA', bond_type: 'fixed_rate', settlement_days: 2 }, market_data: flatMarketData(TODAY, 0.045), yield_override: 0.045 },
  { bond: { isin: 'US912828ZU47', face_value: 1000, coupon_rate: 0.03, issue_date: '2024-01-01', maturity_date: '2029-01-01', coupon_frequency: 2, day_count: 'ACT/ACT ICMA', bond_type: 'fixed_rate', settlement_days: 2 }, market_data: flatMarketData(TODAY, 0.035), yield_override: 0.035 },
  { bond: { isin: 'US912828ZV20', face_value: 1000, coupon_rate: 0.07, issue_date: '2024-01-01', maturity_date: '2054-01-01', coupon_frequency: 2, day_count: 'ACT/ACT ICMA', bond_type: 'fixed_rate', settlement_days: 2 }, market_data: flatMarketData(TODAY, 0.065), yield_override: 0.065 },
];

export default function BatchPricing() {
  const [result, setResult] = useState<BatchPriceResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState('');

  const runSample = async () => {
    setLoading(true); setErr(''); setResult(null);
    try {
      const r = await priceBatch({ requests: SAMPLE_REQUESTS });
      setResult(r);
    } catch (e: any) {
      setErr(e?.message ?? 'Error');
    } finally {
      setLoading(false);
    }
  };

  const errKeys = result ? Object.keys(result.errors) : [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">Batch Pricing</h1>
        <p className="text-slate-400 text-sm">Price multiple bonds in parallel using ThreadPoolExecutor</p>
      </div>

      <div className="flex gap-3">
        <button
          onClick={runSample}
          disabled={loading}
          className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium px-4 py-2 rounded transition-colors"
        >
          {loading ? 'Running batch…' : 'Run Sample Batch (3 bonds)'}
        </button>
      </div>

      {err && <div className="text-red-400 text-sm bg-red-900/20 border border-red-800 rounded p-3 break-all">{err}</div>}

      {result && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {([
              ['Total', result.total_priced + result.total_errors],
              ['Succeeded', result.total_priced],
              ['Failed', result.total_errors],
              ['Duration (ms)', result.elapsed_ms.toFixed(1)],
            ] as [string, any][]).map(([l, v]) => (
              <div key={l} className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-3">
                <div className="text-slate-400 text-xs mb-1">{l}</div>
                <div className="text-slate-100 text-lg font-semibold">{v}</div>
              </div>
            ))}
          </div>

          {errKeys.length > 0 && (
            <div className="bg-red-900/10 border border-red-800 rounded p-3">
              <div className="text-red-400 text-xs font-medium mb-1">Errors</div>
              {errKeys.map(k => (
                <div key={k} className="text-red-300 text-xs">{k}: {result.errors[k]}</div>
              ))}
            </div>
          )}

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4 overflow-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-slate-400 border-b border-[#1e2d4a]">
                  <th className="text-left pb-2">ISIN</th>
                  <th className="text-right pb-2">Clean Price</th>
                  <th className="text-right pb-2">Dirty Price</th>
                  <th className="text-right pb-2">YTM</th>
                  <th className="text-right pb-2">Mod Duration</th>
                  <th className="text-right pb-2">DV01</th>
                </tr>
              </thead>
              <tbody>
                {result.results.map((r, i) => (
                  <tr key={i} className="border-b border-[#1e2d4a]/50 hover:bg-[#0d1526]">
                    <td className="py-1.5 font-mono text-slate-300">{r.isin}</td>
                    <td className="py-1.5 text-right font-mono">{r.clean_price.toFixed(6)}</td>
                    <td className="py-1.5 text-right font-mono">{r.dirty_price.toFixed(6)}</td>
                    <td className="py-1.5 text-right font-mono">{(r.yield_to_maturity * 100).toFixed(4)}%</td>
                    <td className="py-1.5 text-right font-mono">{r.modified_duration.toFixed(4)}</td>
                    <td className="py-1.5 text-right font-mono text-blue-400">{r.dv01.toFixed(6)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
