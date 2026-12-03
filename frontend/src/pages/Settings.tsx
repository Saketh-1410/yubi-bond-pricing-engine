import React, { useEffect, useState } from 'react';
import { getSystemInfo } from '../services/api';
import type { SystemInfo } from '../types';

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between py-2 border-b border-[#1e2d4a] last:border-0">
      <span className="text-slate-400 text-sm">{label}</span>
      <span className="text-slate-100 text-sm font-mono break-all text-right max-w-xs">{value}</span>
    </div>
  );
}

export default function Settings() {
  const [info, setInfo] = useState<SystemInfo | null>(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    getSystemInfo().then(setInfo).catch(() => setErr('Could not fetch system info — is the backend running?'));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">Settings & System Info</h1>
        <p className="text-slate-400 text-sm">Backend configuration and environment details</p>
      </div>

      {err && <div className="text-amber-400 text-sm bg-amber-900/10 border border-amber-800 rounded p-3">{err}</div>}

      {info ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
            <div className="text-slate-300 text-sm font-medium mb-2">Runtime</div>
            <Row label="API Version" value={info.api_version} />
            <Row label="Python" value={info.python_version} />
            <Row label="Platform" value={info.platform} />
            <Row label="Uptime" value={`${info.uptime_seconds}s`} />
          </div>

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
            <div className="text-slate-300 text-sm font-medium mb-2">Dependencies</div>
            <Row label="NumPy" value={info.numpy_version} />
            <Row label="SciPy" value={info.scipy_version} />
            <Row label="Pandas" value={info.pandas_version} />
          </div>

          <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4 md:col-span-2">
            <div className="text-slate-300 text-sm font-medium mb-2">Market Data CSV</div>
            <Row label="Path" value={info.csv_data.path} />
            <Row label="Loaded" value={info.csv_data.exists ? 'Yes' : 'No'} />
            <Row label="Size" value={`${info.csv_data.size_mb} MB`} />
          </div>
        </div>
      ) : (
        !err && <div className="text-slate-500 text-sm">Loading…</div>
      )}
    </div>
  );
}
