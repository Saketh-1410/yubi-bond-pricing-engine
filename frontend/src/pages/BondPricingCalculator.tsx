import React, { useState } from 'react';
import { priceBond, flatMarketData } from '../services/api';
import { useApp } from '../context/AppContext';
import type { PriceResult } from '../types';

const DEFAULT = {
  isin: 'US912828ZT64',
  face_value: 1000,
  coupon_rate: 0.05,
  issue_date: '2024-01-01',
  maturity_date: '2034-01-01',
  settlement_date: '2024-06-01',
  ytm: 0.045,
  coupon_frequency: 2,         // integer: 1=annual, 2=semi, 4=quarterly, 12=monthly
  day_count: 'ACT/ACT ICMA',  // exact string enum value from backend
  bond_type: 'fixed_rate',    // exact string enum value from backend
};

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between py-1.5 border-b border-[#1e2d4a] last:border-0">
      <span className="text-slate-400 text-sm">{label}</span>
      <span className="text-slate-100 text-sm font-mono">{value}</span>
    </div>
  );
}

export default function BondPricingCalculator() {
  const { setLastResult, setLastRequest } = useApp();
  const [form, setForm] = useState(DEFAULT);
  const [result, setResult] = useState<PriceResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState('');

  const set = (k: string, v: any) => setForm(f => ({ ...f, [k]: v }));

  const submit = async () => {
    setLoading(true); setErr(''); setResult(null);
    try {
      const req = {
        bond: {
          isin: form.isin.padEnd(12, '0').slice(0, 12),
          face_value: Number(form.face_value),
          coupon_rate: Number(form.coupon_rate),
          issue_date: form.issue_date,
          maturity_date: form.maturity_date,
          coupon_frequency: Number(form.coupon_frequency),
          day_count: form.day_count,
          bond_type: form.bond_type,
          settlement_days: 2,
        },
        market_data: flatMarketData(form.settlement_date, Number(form.ytm)),
        settlement_date: form.settlement_date,
        yield_override: Number(form.ytm),
      };
      const r = await priceBond(req);
      setResult(r);
      setLastResult(r);
      setLastRequest(req);
    } catch (e: any) {
      setErr(e?.message ?? 'Error');
    } finally {
      setLoading(false);
    }
  };

  const inp = 'w-full bg-[#0d1526] border border-[#1e2d4a] rounded px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-blue-500';
  const lbl = 'text-xs text-slate-400 mb-1 block';

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">Bond Pricing Calculator</h1>
        <p className="text-slate-400 text-sm">ICMA-compliant dirty/clean price, accrued interest, duration, convexity</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4 space-y-3">
          <div className="text-slate-300 text-sm font-medium mb-1">Bond Parameters</div>
          <div>
            <label className={lbl}>ISIN (12 chars)</label>
            <input className={inp} value={form.isin} onChange={e => set('isin', e.target.value)} maxLength={12} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className={lbl}>Face Value</label><input className={inp} type="number" value={form.face_value} onChange={e => set('face_value', e.target.value)} /></div>
            <div><label className={lbl}>Coupon Rate (decimal)</label><input className={inp} type="number" step="0.001" value={form.coupon_rate} onChange={e => set('coupon_rate', e.target.value)} /></div>
            <div><label className={lbl}>Issue Date</label><input className={inp} type="date" value={form.issue_date} onChange={e => set('issue_date', e.target.value)} /></div>
            <div><label className={lbl}>Maturity Date</label><input className={inp} type="date" value={form.maturity_date} onChange={e => set('maturity_date', e.target.value)} /></div>
            <div><label className={lbl}>Settlement Date</label><input className={inp} type="date" value={form.settlement_date} onChange={e => set('settlement_date', e.target.value)} /></div>
            <div><label className={lbl}>YTM (decimal)</label><input className={inp} type="number" step="0.001" value={form.ytm} onChange={e => set('ytm', e.target.value)} /></div>
            <div>
              <label className={lbl}>Coupon Frequency</label>
              <select className={inp} value={form.coupon_frequency} onChange={e => set('coupon_frequency', Number(e.target.value))}>
                <option value={1}>Annual</option>
                <option value={2}>Semi-Annual</option>
                <option value={4}>Quarterly</option>
                <option value={12}>Monthly</option>
              </select>
            </div>
            <div>
              <label className={lbl}>Day Count</label>
              <select className={inp} value={form.day_count} onChange={e => set('day_count', e.target.value)}>
                <option value="ACT/ACT ICMA">ACT/ACT ICMA</option>
                <option value="ACT/ACT ISDA">ACT/ACT ISDA</option>
                <option value="ACT/360">ACT/360</option>
                <option value="ACT/365">ACT/365</option>
                <option value="30/360">30/360</option>
                <option value="30E/360">30E/360</option>
              </select>
            </div>
          </div>
          <button
            onClick={submit}
            disabled={loading}
            className="w-full mt-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium py-2 rounded transition-colors"
          >
            {loading ? 'Pricing…' : 'Price Bond'}
          </button>
          {err && <div className="text-red-400 text-xs mt-2 break-all">{err}</div>}
        </div>

        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
          <div className="text-slate-300 text-sm font-medium mb-3">Results</div>
          {result ? (
            <div>
              <Row label="Dirty Price" value={result.dirty_price.toFixed(8)} />
              <Row label="Clean Price" value={result.clean_price.toFixed(8)} />
              <Row label="Accrued Interest" value={result.accrued_interest.toFixed(8)} />
              <Row label="YTM" value={`${(result.yield_to_maturity * 100).toFixed(6)}%`} />
              <Row label="Macaulay Duration" value={result.macaulay_duration.toFixed(6)} />
              <Row label="Modified Duration" value={result.modified_duration.toFixed(6)} />
              <Row label="DV01" value={result.dv01.toFixed(8)} />
              <Row label="Convexity" value={result.convexity.toFixed(6)} />
              <Row label="Cash Flows" value={String(result.cash_flows.length)} />
              <Row label="Method" value={result.pricing_method} />
              {result.warnings.length > 0 && (
                <div className="mt-2 text-amber-400 text-xs">{result.warnings.join('; ')}</div>
              )}
            </div>
          ) : (
            <div className="text-slate-500 text-sm mt-8 text-center">Enter parameters and click Price Bond</div>
          )}
        </div>
      </div>
    </div>
  );
}
