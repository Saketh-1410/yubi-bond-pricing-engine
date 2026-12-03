import React, { useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine } from 'recharts';
import { runScenario } from '../services/api';
import { useApp } from '../context/AppContext';
import type { ScenarioResult, ScenarioResponse } from '../types';

// Shocks in decimal (e.g. -0.02 = -200bps)
const SHOCKS = [-0.02, -0.01, -0.005, -0.0025, 0, 0.0025, 0.005, 0.01, 0.02];

export default function RiskSensitivity() {
  const { lastResult, lastRequest } = useApp();
  const [response, setResponse] = useState<ScenarioResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState('');

  const run = async () => {
    if (!lastResult || !lastRequest) { setErr('Price a bond first'); return; }
    setLoading(true); setErr('');
    try {
      const r = await runScenario(lastRequest.bond, lastRequest.market_data, SHOCKS);
      setResponse(r);
    } catch (e: any) {
      setErr(e?.message ?? 'Error');
    } finally {
      setLoading(false);
    }
  };

  const scenarios = response?.scenarios ?? [];

  const chartData = scenarios.map(s => ({
    shock: `${s.shock_bp > 0 ? '+' : ''}${s.shock_bp}bps`,
    exact: s.exact_dp != null ? parseFloat(s.exact_dp.toFixed(4)) : null,
    approx: parseFloat(s.approx_dp.toFixed(4)),
  }));

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">Risk & Sensitivity</h1>
        <p className="text-slate-400 text-sm">Rate shock scenarios — exact repricing vs duration-convexity approximation</p>
      </div>

      {lastResult ? (
        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
          <div className="text-slate-300 text-sm font-medium mb-2">Last Priced Bond — Risk Metrics</div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              ['Macaulay Duration', lastResult.macaulay_duration.toFixed(6)],
              ['Modified Duration', lastResult.modified_duration.toFixed(6)],
              ['DV01', lastResult.dv01.toFixed(8)],
              ['Convexity', lastResult.convexity.toFixed(6)],
            ].map(([l, v]) => (
              <div key={l} className="bg-[#0d1526] rounded p-3">
                <div className="text-slate-500 text-xs mb-0.5">{l}</div>
                <div className="text-slate-100 text-sm font-mono">{v}</div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="text-slate-500 text-sm bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-6 text-center">
          Price a bond on the Bond Pricing page to enable risk analysis
        </div>
      )}

      <button
        onClick={run}
        disabled={loading || !lastResult}
        className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium px-4 py-2 rounded transition-colors"
      >
        {loading ? 'Running scenarios…' : 'Run Rate Shock Scenarios'}
      </button>

      {err && <div className="text-red-400 text-sm">{err}</div>}

      {scenarios.length > 0 && (
        <>
          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
            <div className="text-slate-300 text-sm font-medium mb-3">Price Delta by Rate Shock (Blue = Exact, Amber = Approx)</div>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
                <XAxis dataKey="shock" tick={{ fill: '#64748b', fontSize: 10 }} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ background: '#0a0e1a', border: '1px solid #1e2d4a', borderRadius: 6 }}
                  labelStyle={{ color: '#94a3b8' }}
                />
                <ReferenceLine y={0} stroke="#1e2d4a" />
                <Bar dataKey="exact" fill="#3b82f6" name="Exact ΔP" />
                <Bar dataKey="approx" fill="#f59e0b" name="Approx ΔP" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4 overflow-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-slate-400 border-b border-[#1e2d4a]">
                  <th className="text-left pb-2">Shock (bps)</th>
                  <th className="text-right pb-2">Shocked YTM</th>
                  <th className="text-right pb-2">Exact Price</th>
                  <th className="text-right pb-2">Exact ΔP</th>
                  <th className="text-right pb-2">Approx ΔP</th>
                  <th className="text-right pb-2">Approx Error</th>
                </tr>
              </thead>
              <tbody>
                {scenarios.map((s, i) => (
                  <tr key={i} className="border-b border-[#1e2d4a]/50 hover:bg-[#0d1526]">
                    <td className="py-1.5 font-mono">{s.shock_bp > 0 ? '+' : ''}{s.shock_bp}</td>
                    <td className="py-1.5 text-right font-mono">{(s.shocked_ytm * 100).toFixed(4)}%</td>
                    <td className="py-1.5 text-right font-mono">{s.exact_price?.toFixed(6) ?? '—'}</td>
                    <td className={`py-1.5 text-right font-mono ${(s.exact_dp ?? 0) >= 0 ? 'text-emerald-400' : 'text-red-400'}`}>
                      {s.exact_dp?.toFixed(6) ?? '—'}
                    </td>
                    <td className="py-1.5 text-right font-mono text-amber-400">{s.approx_dp.toFixed(6)}</td>
                    <td className="py-1.5 text-right font-mono text-slate-400">
                      {s.approx_error_pct != null ? `${s.approx_error_pct.toFixed(4)}%` : '—'}
                    </td>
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
