import React, { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from 'recharts';
import { getYieldCurve, getAvailableDates } from '../services/api';
import type { YieldCurveData } from '../types';

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#a855f7'];

export default function YieldCurveAnalytics() {
  const [dates, setDates] = useState<string[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [curves, setCurves] = useState<YieldCurveData[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    getAvailableDates().then(d => {
      setDates(d);
      if (d.length) setSelected([d[0]]);
    });
  }, []);

  useEffect(() => {
    if (!selected.length) return;
    setLoading(true);
    Promise.all(selected.map(d => getYieldCurve(d)))
      .then(setCurves)
      .finally(() => setLoading(false));
  }, [selected]);

  const toggleDate = (d: string) => {
    setSelected(prev =>
      prev.includes(d) ? prev.filter(x => x !== d) : prev.length < 5 ? [...prev, d] : prev
    );
  };

  const allTenors = curves.length
    ? Object.keys(curves[0].rates)
    : [];

  const chartData = allTenors.map(t => {
    const row: any = { tenor: t };
    curves.forEach(c => { row[c.date] = (c.rates[t] * 100).toFixed(3); });
    return row;
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">Yield Curve Analytics</h1>
        <p className="text-slate-400 text-sm">US Treasury yield curve — select up to 5 dates</p>
      </div>

      <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
        <div className="text-slate-300 text-sm font-medium mb-2">Available Dates ({dates.length})</div>
        <div className="flex flex-wrap gap-2 max-h-32 overflow-y-auto">
          {dates.slice(0, 60).map(d => (
            <button
              key={d}
              onClick={() => toggleDate(d)}
              className={`text-xs px-2 py-1 rounded transition-colors ${
                selected.includes(d)
                  ? 'bg-blue-600 text-white'
                  : 'bg-[#0d1526] text-slate-400 hover:text-slate-200 border border-[#1e2d4a]'
              }`}
            >
              {d}
            </button>
          ))}
        </div>
      </div>

      {loading && <div className="text-slate-400 text-sm">Loading curves…</div>}

      {chartData.length > 0 && !loading && (
        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
          <div className="text-slate-300 text-sm font-medium mb-3">Yield Curves</div>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
              <XAxis dataKey="tenor" tick={{ fill: '#64748b', fontSize: 11 }} />
              <YAxis tick={{ fill: '#64748b', fontSize: 11 }} tickFormatter={v => `${v}%`} domain={['auto', 'auto']} />
              <Tooltip
                contentStyle={{ background: '#0a0e1a', border: '1px solid #1e2d4a', borderRadius: 6 }}
                labelStyle={{ color: '#94a3b8' }}
                formatter={(v: any, n: string) => [`${v}%`, n]}
              />
              <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} />
              {curves.map((c, i) => (
                <Line key={c.date} type="monotone" dataKey={c.date} stroke={COLORS[i % COLORS.length]} dot={{ r: 2 }} strokeWidth={1.5} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {curves.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {curves.map((c, i) => (
            <div key={c.date} className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
              <div className="flex items-center gap-2 mb-2">
                <span className="w-3 h-3 rounded-full" style={{ background: COLORS[i % COLORS.length] }} />
                <span className="text-slate-300 text-sm font-medium">{c.date}</span>
              </div>
              {Object.entries(c.rates).map(([t, r]) => (
                <div key={t} className="flex justify-between text-xs py-0.5">
                  <span className="text-slate-500">{t}</span>
                  <span className="text-slate-300 font-mono">{(r * 100).toFixed(3)}%</span>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
