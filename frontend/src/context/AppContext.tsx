import React, { createContext, useContext, useState, ReactNode } from 'react';
import type { PriceResult, PriceRequest } from '../types';

interface AppContextType {
  lastResult: PriceResult | null;
  setLastResult: (r: PriceResult | null) => void;
  lastRequest: PriceRequest | null;
  setLastRequest: (r: PriceRequest | null) => void;
  backendOnline: boolean;
  setBackendOnline: (v: boolean) => void;
  latestMarketDate: string | null;
  setLatestMarketDate: (d: string | null) => void;
}

const AppContext = createContext<AppContextType>({
  lastResult: null, setLastResult: () => {},
  lastRequest: null, setLastRequest: () => {},
  backendOnline: false, setBackendOnline: () => {},
  latestMarketDate: null, setLatestMarketDate: () => {},
});

export const AppProvider = ({ children }: { children: ReactNode }) => {
  const [lastResult, setLastResult] = useState<PriceResult | null>(null);
  const [lastRequest, setLastRequest] = useState<PriceRequest | null>(null);
  const [backendOnline, setBackendOnline] = useState(false);
  const [latestMarketDate, setLatestMarketDate] = useState<string | null>(null);

  return (
    <AppContext.Provider value={{
      lastResult, setLastResult,
      lastRequest, setLastRequest,
      backendOnline, setBackendOnline,
      latestMarketDate, setLatestMarketDate,
    }}>
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => useContext(AppContext);
