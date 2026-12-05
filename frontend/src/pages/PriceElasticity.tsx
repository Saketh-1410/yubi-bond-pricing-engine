import React, { useState } from 'react';
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine,
} from 'recharts';
import { useApp } from '../context/AppContext';
import { computeElasticity } from '../services/api';
import type { ElasticityResponse } from '../types';

export default function PriceElasticity() {
  const { lastResult, lastRequest } = useApp();
  const [response, setResponse] = useState<ElasticityResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState('');
  const [beta, setBeta] = useState('1.5');
  const [rangeP, setRangeP] = useState('10');

  const run = async () => {
    if (!lastResult || !lastRequest) { setErr('Price a bond first on the Bond Pricing page'); return; }
    setLoading(true); setErr('');
    try {
      const r = await computeElasticity(
        lastRequest.bond,
        lastRequest.market_data,
        parseFloat(beta),
        parseFloat(rangeP),
      );
      setResponse(r);
    } catch (e: any) {
      setErr(e?.message ?? 'Error');
    } finally {
      setLoading(false);
    }
  };

  const curve = response?.demand_curve ?? [];

  const demandChartData = curve.map(pt => ({
    price: pt.clean_price.toFixed(3),
    demand: parseFloat(pt.modelled_demand.toFixed(4)),
  }));

  const pedChartData = curve.map(pt => ({
    price: pt.clean_price.toFixed(3),
    ped: isFinite(pt.price_elasticity_of_demand)
      ? parseFloat(pt.price_elasticity_of_demand.toFixed(4))
      : null,
    yep: parseFloat(pt.yield_elasticity_of_price.toFixed(4)),
  }));

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">Price Elasticity of Demand</h1>
        <p className="text-slate-400 text-sm">
          Modelled investor demand response to bond price changes — PED and yield elasticity
        </p>
      </div>

      <div className="bg-amber-900/20 border border-amber-700/40 rounded-lg p-3 text-xs text-amber-300">
        <span className="font-semibold">MODELLED DATA:</span> Actual market demand is not observed.
        Results use a stylised demand proxy model (Q ∝ excess yield^β). Parameters β and floor rate
        are not calibrated to market data. Do not interpret as market-calibrated demand curves.
      </div>

      {lastResult ? (
        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
          <div className="text-slate-300 text-sm font-medium mb-2">Base Bond — Risk Metrics</div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              ['Base YTM', `${(lastResult.yield_to_maturity * 100).toFixed(4)}%`],
              ['Clean Price', lastResult.clean_price.toFixed(4)],
              ['Modified Duration', lastResult.modified_duration.toFixed(4)],
              ['Convexity', lastResult.convexity.toFixed(4)],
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
          Price a bond on the Bond Pricing page to enable elasticity analysis
        </div>
      )}

      <div className="flex flex-wrap gap-4 items-end">
        <div>
          <label className="block text-slate-400 text-xs mb-1">Demand Beta (β)</label>
          <input
            type="number" step="0.1" min="0.1" max="10"
            value={beta} onChange={e => setBeta(e.target.value)}
            className="bg-[#0d1526] border border-[#1e2d4a] text-slate-100 text-sm rounded px-3 py-1.5 w-24 font-mono"
          />
        </div>
        <div>
          <label className="block text-slate-400 text-xs mb-1">Price Range ±%</label>
          <input
            type="number" step="1" min="1" max="30"
            value={rangeP} onChange={e => setRangeP(e.target.value)}
            className="bg-[#0d1526] border border-[#1e2d4a] text-slate-100 text-sm rounded px-3 py-1.5 w-24 font-mono"
          />
        </div>
        <button
          onClick={run}
          disabled={loading || !lastResult}
          className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium px-4 py-2 rounded transition-colors"
        >
          {loading ? 'Computing…' : 'Compute Elasticity'}
        </button>
      </div>

      {err && <div className="text-red-400 text-sm">{err}</div>}

      {response && (
        <>
          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
            <div className="text-slate-300 text-sm font-medium mb-2">Base Elasticity Metrics</div>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {[
                ['Yield Elasticity of Price', response.yield_elasticity_of_price.toFixed(4)],
                ['Demand Beta (β)', response.demand_beta.toFixed(2)],
                ['Floor Rate', `${(response.floor_rate * 100).toFixed(3)}%`],
              ].map(([l, v]) => (
                <div key={l} className="bg-[#0d1526] rounded p-3">
                  <div className="text-slate-500 text-xs mb-0.5">{l}</div>
                  <div className="text-slate-100 text-sm font-mono">{v}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
            <div className="text-slate-300 text-sm font-medium mb-1">Modelled Demand vs Price</div>
            <div className="text-slate-500 text-xs mb-3">Demand normalised to 1.0 at base price (dashed line)</div>
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={demandChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
                <XAxis dataKey="price" tick={{ fill: '#64748b', fontSize: 10 }} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ background: '#0a0e1a', border: '1px solid #1e2d4a', borderRadius: 6 }}
                  labelStyle={{ color: '#94a3b8' }}
                />
                <ReferenceLine y={1.0} stroke="#3b82f6" strokeDasharray="4 4" />
                <Line type="monotone" dataKey="demand" stroke="#34d399" dot={false} name="Modelled Demand" />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
            <div className="text-slate-300 text-sm font-medium mb-1">Price Elasticity vs Price</div>
            <div className="text-slate-500 text-xs mb-3">PED (green, modelled) · Yield Elasticity of Price (blue, deterministic)</div>
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={pedChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
                <XAxis dataKey="price" tick={{ fill: '#64748b', fontSize: 10 }} />
                <YAxis tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ background: '#0a0e1a', border: '1px solid #1e2d4a', borderRadius: 6 }}
                  labelStyle={{ color: '#94a3b8' }}
                />
                <ReferenceLine y={0} stroke="#1e2d4a" />
                <Line type="monotone" dataKey="ped" stroke="#34d399" dot={false} name="PED (Modelled)" connectNulls={false} />
                <Line type="monotone" dataKey="yep" stroke="#3b82f6" dot={false} name="Yield Elasticity of Price" />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
            <div className="text-slate-300 text-sm font-medium mb-2">Model Assumptions</div>
            <ul className="space-y-1">
              {response.assumptions.map((a, i) => (
                <li key={i} className="text-slate-400 text-xs flex gap-2">
                  <span className="text-slate-600">·</span>{a}
                </li>
              ))}
            </ul>
          </div>

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4 overflow-auto">
            <div className="text-slate-300 text-sm font-medium mb-2">Demand Curve Data</div>
            <table className="w-full text-xs">
              <thead>
                <tr className="text-slate-400 border-b border-[#1e2d4a]">
                  <th className="text-left pb-2">Clean Price</th>
                  <th className="text-right pb-2">YTM</th>
                  <th className="text-right pb-2">Modelled Demand</th>
                  <th className="text-right pb-2">PED (Modelled)</th>
                  <th className="text-right pb-2">Yield Elast. of Price</th>
                </tr>
              </thead>
              <tbody>
                {response.demand_curve.map((pt, i) => (
                  <tr key={i} className="border-b border-[#1e2d4a]/50 hover:bg-[#0d1526]">
                    <td className="py-1.5 font-mono">{pt.clean_price.toFixed(4)}</td>
                    <td className="py-1.5 text-right font-mono">{(pt.ytm * 100).toFixed(4)}%</td>
                    <td className="py-1.5 text-right font-mono text-emerald-400">{pt.modelled_demand.toFixed(4)}</td>
                    <td className="py-1.5 text-right font-mono text-amber-400">
                      {isFinite(pt.price_elasticity_of_demand) ? pt.price_elasticity_of_demand.toFixed(4) : '—'}
                    </td>
                    <td className="py-1.5 text-right font-mono text-blue-400">{pt.yield_elasticity_of_price.toFixed(4)}</td>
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
