import React from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { useApp } from '../context/AppContext';

export default function CashFlowAnalysis() {
  const { lastResult } = useApp();
  const cfs = lastResult?.cash_flows ?? [];

  const exportCSV = () => {
    if (!cfs.length) return;
    const header = 'date,coupon,principal,total,discount_factor,present_value';
    const rows = cfs.map(c =>
      `${c.date},${c.coupon},${c.principal},${c.total},${c.discount_factor},${c.present_value}`
    );
    const blob = new Blob([[header, ...rows].join('\n')], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = 'cashflows.csv'; a.click();
    URL.revokeObjectURL(url);
  };

  const chartData = cfs.map(c => ({
    date: c.date,
    coupon: c.coupon,
    principal: c.principal,
    pv: c.present_value,
  }));

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-slate-100">Cash Flow Analysis</h1>
          <p className="text-slate-400 text-sm">
            {cfs.length ? `${cfs.length} cash flows · ISIN: ${lastResult?.isin}` : 'Price a bond first to see cash flows'}
          </p>
        </div>
        {cfs.length > 0 && (
          <button onClick={exportCSV} className="text-xs bg-[#1e2d4a] hover:bg-[#263d5e] text-slate-300 px-3 py-1.5 rounded transition-colors">
            Export CSV
          </button>
        )}
      </div>

      {cfs.length > 0 ? (
        <>
          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
            <div className="text-slate-300 text-sm font-medium mb-3">Cash Flow Schedule</div>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
                <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 10 }} interval="preserveStartEnd" />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ background: '#0a0e1a', border: '1px solid #1e2d4a', borderRadius: 6 }}
                  labelStyle={{ color: '#94a3b8' }}
                />
                <Bar dataKey="coupon" stackId="a" fill="#3b82f6" name="Coupon" />
                <Bar dataKey="principal" stackId="a" fill="#10b981" name="Principal" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4 overflow-auto max-h-80">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-slate-400 border-b border-[#1e2d4a]">
                  <th className="text-left pb-2">Date</th>
                  <th className="text-right pb-2">Coupon</th>
                  <th className="text-right pb-2">Principal</th>
                  <th className="text-right pb-2">Total</th>
                  <th className="text-right pb-2">Discount Factor</th>
                  <th className="text-right pb-2">PV</th>
                </tr>
              </thead>
              <tbody>
                {cfs.map((c, i) => (
                  <tr key={i} className="border-b border-[#1e2d4a]/50 hover:bg-[#0d1526]">
                    <td className="py-1 text-slate-300 font-mono">{c.date}</td>
                    <td className="py-1 text-right font-mono">{c.coupon.toFixed(4)}</td>
                    <td className="py-1 text-right font-mono">{c.principal.toFixed(4)}</td>
                    <td className="py-1 text-right font-mono">{c.total.toFixed(4)}</td>
                    <td className="py-1 text-right font-mono">{c.discount_factor.toFixed(8)}</td>
                    <td className="py-1 text-right font-mono text-blue-400">{c.present_value.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-16 text-center text-slate-500 text-sm">
          No cash flows available. Price a bond on the Bond Pricing page first.
        </div>
      )}
    </div>
  );
}
