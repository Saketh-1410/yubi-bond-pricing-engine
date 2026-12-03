import React, { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { getAnalyticsSummary, getLatestCurve } from '../services/api';
import type { AnalyticsSummary, YieldCurveData } from '../types';

function MetricCard({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
      <div className="text-slate-400 text-xs mb-1">{label}</div>
      <div className="text-slate-100 text-xl font-semibold">{value}</div>
      {sub && <div className="text-slate-500 text-xs mt-1">{sub}</div>}
    </div>
  );
}

export default function Overview() {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [curve, setCurve] = useState<YieldCurveData | null>(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    getAnalyticsSummary().then(setSummary).catch(() => setErr('Backend unreachable — start the server on port 8000'));
    getLatestCurve().then(setCurve).catch(() => {});
  }, []);

  const chartData = curve
    ? Object.entries(curve.rates).map(([t, r]) => ({ tenor: t, yield: (r * 100).toFixed(3) }))
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">Overview</h1>
        <p className="text-slate-400 text-sm">Bond Pricing Engine · Real-time dashboard</p>
      </div>

      {err && <div className="text-amber-400 text-sm bg-amber-900/20 border border-amber-800 rounded p-3">{err}</div>}

      <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
        <MetricCard label="Total Bonds Priced" value={summary ? String(summary.total_priced) : '—'} />
        <MetricCard label="Total Errors" value={summary ? String(summary.total_errors) : '—'} />
        <MetricCard
          label="Last YTM"
          value={summary?.last_ytm != null ? `${(summary.last_ytm * 100).toFixed(4)}%` : '—'}
        />
        <MetricCard
          label="Last Clean Price"
          value={summary?.last_price != null ? summary.last_price.toFixed(6) : '—'}
        />
        <MetricCard
          label="Market Data Date"
          value={curve?.date ?? '—'}
          sub="Latest US Treasury"
        />
        <MetricCard
          label="Uptime"
          value={summary?.uptime_seconds != null ? `${Math.round(summary.uptime_seconds)}s` : '—'}
          sub={summary?.pricing_engine_status}
        />
      </div>

      {chartData.length > 0 && (
        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
          <div className="text-slate-300 text-sm font-medium mb-3">US Treasury Yield Curve — {curve?.date}</div>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
              <XAxis dataKey="tenor" tick={{ fill: '#64748b', fontSize: 11 }} />
              <YAxis tick={{ fill: '#64748b', fontSize: 11 }} tickFormatter={v => `${v}%`} domain={['auto', 'auto']} />
              <Tooltip
                contentStyle={{ background: '#0a0e1a', border: '1px solid #1e2d4a', borderRadius: 6 }}
                labelStyle={{ color: '#94a3b8' }}
                formatter={(v: any) => [`${v}%`, 'Yield']}
              />
              <Line type="monotone" dataKey="yield" stroke="#3b82f6" dot={{ r: 3 }} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
