import React, { useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { getBenchmark, getTestResults } from '../services/api';
import type { BenchmarkResult, TestResult } from '../types';

export default function SystemVerification() {
  const [bench, setBench] = useState<BenchmarkResult | null>(null);
  const [tests, setTests] = useState<TestResult | null>(null);
  const [loadingB, setLoadingB] = useState(false);
  const [loadingT, setLoadingT] = useState(false);

  const runBenchmark = async () => {
    setLoadingB(true);
    try { setBench(await getBenchmark()); } finally { setLoadingB(false); }
  };

  const runTests = async () => {
    setLoadingT(true);
    try { setTests(await getTestResults()); } finally { setLoadingT(false); }
  };

  const benchChartData = bench
    ? [
        { label: 'Min', ms: bench.min_ms },
        { label: 'P50', ms: bench.p50_ms },
        { label: 'Avg', ms: bench.avg_ms },
        { label: 'P95', ms: bench.p95_ms },
        { label: 'P99', ms: bench.p99_ms },
        { label: 'Max', ms: bench.max_ms },
      ]
    : [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">System Verification</h1>
        <p className="text-slate-400 text-sm">Benchmark latency (200 trials) and test suite results (118 tests)</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="text-slate-300 text-sm font-medium">Pricing Benchmark</div>
            <button
              onClick={runBenchmark}
              disabled={loadingB}
              className="text-xs bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-3 py-1.5 rounded transition-colors"
            >
              {loadingB ? 'Running…' : 'Run Benchmark'}
            </button>
          </div>
          {bench ? (
            <>
              <div className="grid grid-cols-2 gap-2 mb-3">
                {([
                  ['Avg', `${bench.avg_ms.toFixed(3)}ms`],
                  ['P95', `${bench.p95_ms.toFixed(3)}ms`],
                  ['P99', `${bench.p99_ms.toFixed(3)}ms`],
                  ['Throughput', `${bench.throughput_per_sec.toFixed(0)}/s`],
                ] as [string, string][]).map(([l, v]) => (
                  <div key={l} className="bg-[#0d1526] rounded p-2">
                    <div className="text-slate-500 text-xs">{l}</div>
                    <div className="text-slate-100 text-sm font-mono">{v}</div>
                  </div>
                ))}
              </div>
              <ResponsiveContainer width="100%" height={130}>
                <BarChart data={benchChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
                  <XAxis dataKey="label" tick={{ fill: '#64748b', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#64748b', fontSize: 10 }} tickFormatter={v => `${v}ms`} />
                  <Tooltip
                    contentStyle={{ background: '#0a0e1a', border: '1px solid #1e2d4a', borderRadius: 6 }}
                    formatter={(v: any) => [`${v}ms`, 'Latency']}
                  />
                  <Bar dataKey="ms" fill="#3b82f6" />
                </BarChart>
              </ResponsiveContainer>
            </>
          ) : (
            <div className="text-slate-500 text-sm text-center py-8">Click Run Benchmark to measure latency</div>
          )}
        </div>

        <div className="bg-[#0f1629] border border-[#1e2d4a] rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="text-slate-300 text-sm font-medium">Test Suite</div>
            <button
              onClick={runTests}
              disabled={loadingT}
              className="text-xs bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-3 py-1.5 rounded transition-colors"
            >
              {loadingT ? 'Running…' : 'Run Tests'}
            </button>
          </div>
          {tests ? (
            <div>
              <div className={`text-sm font-medium mb-2 ${tests.return_code === 0 ? 'text-emerald-400' : 'text-red-400'}`}>
                {tests.return_code === 0 ? `All ${tests.passed} tests passed` : `${tests.failed} tests failed`}
              </div>
              <div className="grid grid-cols-2 gap-2 mb-3">
                {([
                  ['Total', tests.total],
                  ['Passed', tests.passed],
                  ['Failed', tests.failed],
                ] as [string, number][]).map(([l, v]) => (
                  <div key={l} className="bg-[#0d1526] rounded p-2">
                    <div className="text-slate-500 text-xs">{l}</div>
                    <div className={`text-sm font-mono ${l === 'Failed' && v > 0 ? 'text-red-400' : 'text-slate-100'}`}>{v}</div>
                  </div>
                ))}
              </div>
              {tests.summary && (
                <div className="text-slate-400 text-xs font-mono bg-[#0d1526] rounded p-2">{tests.summary}</div>
              )}
              <div className="mt-3 space-y-1 max-h-40 overflow-y-auto">
                {Object.entries(tests.categories).map(([cat, items]) => (
                  <div key={cat} className="flex justify-between text-xs">
                    <span className="text-slate-500 capitalize">{cat.replace('_', ' ')}</span>
                    <span className="text-slate-300 font-mono">{(items as any[]).length} tests</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-slate-500 text-sm text-center py-8">Click Run Tests to execute the full test suite</div>
          )}
        </div>
      </div>
    </div>
  );
}
