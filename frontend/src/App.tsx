import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import Overview from './pages/Overview';
import BondPricingCalculator from './pages/BondPricingCalculator';
import CashFlowAnalysis from './pages/CashFlowAnalysis';
import YieldCurveAnalytics from './pages/YieldCurveAnalytics';
import BatchPricing from './pages/BatchPricing';
import RiskSensitivity from './pages/RiskSensitivity';
import PriceElasticity from './pages/PriceElasticity';
import SystemVerification from './pages/SystemVerification';
import Settings from './pages/Settings';
import { AppProvider, useApp } from './context/AppContext';
import { checkHealth, getLatestCurve } from './services/api';

function AppInit() {
  const { setBackendOnline, setLatestMarketDate } = useApp();

  useEffect(() => {
    const poll = async () => {
      try {
        await checkHealth();
        setBackendOnline(true);
      } catch {
        setBackendOnline(false);
      }
    };
    poll();
    const id = setInterval(poll, 10000);

    getLatestCurve().then(d => setLatestMarketDate(d.date)).catch(() => {});

    return () => clearInterval(id);
  }, []);

  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Navigate to="/overview" replace />} />
          <Route path="/overview" element={<Overview />} />
          <Route path="/pricing" element={<BondPricingCalculator />} />
          <Route path="/cashflow" element={<CashFlowAnalysis />} />
          <Route path="/yield-curve" element={<YieldCurveAnalytics />} />
          <Route path="/batch" element={<BatchPricing />} />
          <Route path="/risk" element={<RiskSensitivity />} />
          <Route path="/elasticity" element={<PriceElasticity />} />
          <Route path="/verification" element={<SystemVerification />} />
          <Route path="/settings" element={<Settings />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default function App() {
  return (
    <AppProvider>
      <AppInit />
    </AppProvider>
  );
}
