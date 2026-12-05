import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard, Calculator, BarChart2, TrendingUp,
  Layers, Activity, Shield, Settings, Zap
} from 'lucide-react';

const nav = [
  { to: '/overview', icon: LayoutDashboard, label: 'Overview' },
  { to: '/pricing', icon: Calculator, label: 'Bond Pricing' },
  { to: '/cashflow', icon: BarChart2, label: 'Cash Flow' },
  { to: '/yield-curve', icon: TrendingUp, label: 'Yield Curve' },
  { to: '/batch', icon: Layers, label: 'Batch Pricing' },
  { to: '/risk', icon: Activity, label: 'Risk & Sensitivity' },
  { to: '/elasticity', icon: Zap, label: 'Price Elasticity' },
  { to: '/verification', icon: Shield, label: 'System Verify' },
  { to: '/settings', icon: Settings, label: 'Settings' },
];

export default function Sidebar() {
  return (
    <aside className="w-56 min-h-screen bg-[#0a0e1a] border-r border-[#1e2d4a] flex flex-col">
      <div className="px-4 py-5 border-b border-[#1e2d4a]">
        <div className="text-blue-400 font-bold text-sm tracking-widest uppercase">Yubi</div>
        <div className="text-slate-100 font-semibold text-xs mt-0.5">Bond Pricing Engine</div>
      </div>
      <nav className="flex-1 py-3">
        {nav.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex items-center gap-3 px-4 py-2.5 text-sm transition-colors ${
                isActive
                  ? 'bg-blue-600/20 text-blue-400 border-r-2 border-blue-400'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-[#0f1629]'
              }`
            }
          >
            <Icon size={15} />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="px-4 py-3 border-t border-[#1e2d4a]">
        <div className="text-slate-500 text-xs">v1.0.0 · VIT × Yubi</div>
      </div>
    </aside>
  );
}
