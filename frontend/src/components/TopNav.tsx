import React from 'react';
import { useApp } from '../context/AppContext';

export default function TopNav() {
  const { backendOnline, latestMarketDate } = useApp();

  return (
    <header className="h-11 bg-[#0a0e1a] border-b border-[#1e2d4a] flex items-center justify-end px-5 gap-5">
      {latestMarketDate && (
        <span className="text-slate-400 text-xs">
          Market data: <span className="text-slate-200">{latestMarketDate}</span>
        </span>
      )}
      <span className="text-xs flex items-center gap-1.5">
        <span className={`w-2 h-2 rounded-full ${backendOnline ? 'bg-emerald-400' : 'bg-red-500'}`} />
        <span className={backendOnline ? 'text-emerald-400' : 'text-red-400'}>
          {backendOnline ? 'Backend Online' : 'Backend Offline'}
        </span>
      </span>
    </header>
  );
}
