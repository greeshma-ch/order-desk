// Main App Component with Routing
import { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useParams } from 'react-router-dom';
import { OwnerPanel } from './pages/OwnerPanel';
import { CustomerTracker } from './pages/CustomerTracker';
import { ErrorBoundary } from './components/shared/ErrorBoundary';

// MSW Worker - only enable in development (not in test environment)
let workerReady = false;
let workerStartPromise: Promise<void> | null = null;

// In test environment (vitest), skip worker and mark as ready
const isTestEnv = import.meta.env.VITEST || import.meta.env.MODE === 'test';
const shouldUseMocks = import.meta.env.VITE_USE_MOCKS !== 'false';

if (import.meta.env.DEV && shouldUseMocks && !isTestEnv && typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
  workerStartPromise = import('./mocks/browser').then(({ worker }) => {
    return worker.start({
      onUnhandledRequest: 'bypass',
    }).then(() => {
      workerReady = true;
    });
  });
} else if (isTestEnv) {
  workerReady = true;
}

function HomePage() {
  const [health, setHealth] = useState<string>('checking...');

  useEffect(() => {
    fetch('/api/health')
      .then((res) => res.json())
      .then((data) => {
        if (data.status === 'ok') {
          setHealth('Connected (DB OK)');
        } else {
          setHealth('Degraded');
        }
      })
      .catch(() => {
        setHealth('Offline / Mock mode');
      });
  }, []);

  return (
    <div className="min-h-screen bg-stone-100 flex flex-col items-center justify-center p-6">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-sm border border-stone-200 p-8 text-center">
        <div className="w-12 h-12 bg-amber-100 text-amber-800 rounded-full flex items-center justify-center mx-auto mb-4 font-bold text-xl">
          OD
        </div>
        <h1 className="text-2xl font-bold text-stone-900 mb-2">Order Desk</h1>
        <p className="text-stone-600 text-sm mb-6">
          Human-in-the-loop voice order desk for local food businesses.
        </p>

        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-stone-100 text-stone-700 border border-stone-200 mb-6">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          Backend: {health}
        </div>

        <div className="grid grid-cols-2 gap-3 text-sm">
          <a href="/owner" className="p-4 rounded-xl border border-stone-200 bg-stone-50 text-left hover:border-orange-300 transition-colors">
            <h2 className="font-semibold text-stone-900 mb-1">Owner Panel</h2>
            <p className="text-xs text-stone-500">Tablet-first kitchen view for live order confirmations.</p>
          </a>
          <a href="/track/demo-token" className="p-4 rounded-xl border border-stone-200 bg-stone-50 text-left hover:border-emerald-300 transition-colors">
            <h2 className="font-semibold text-stone-900 mb-1">Customer Tracker</h2>
            <p className="text-xs text-stone-500">Mobile-first timeline with live spoken updates.</p>
          </a>
        </div>
      </div>
    </div>
  );
}

// Type-safe route component for CustomerTracker
function CustomerTrackerRoute() {
  const { token } = useParams<{ token: string }>();
  return (
    <ErrorBoundary>
      <CustomerTracker token={token || ''} />
    </ErrorBoundary>
  );
}

// Wrapped OwnerPanel with ErrorBoundary
function OwnerPanelRoute() {
  return (
    <ErrorBoundary>
      <OwnerPanel />
    </ErrorBoundary>
  );
}

// Wait for MSW worker to be ready before rendering routes
function AppRoutes() {
  const shouldUseMocks = import.meta.env.VITE_USE_MOCKS !== 'false';
  const [ready, setReady] = useState(!import.meta.env.DEV || !shouldUseMocks || workerReady);

  useEffect(() => {
    if (import.meta.env.DEV && shouldUseMocks && !workerReady && workerStartPromise) {
      workerStartPromise.then(() => setReady(true));
    }
  }, [shouldUseMocks]);

  if (!ready) {
    return (
      <div className="min-h-screen bg-stone-100 flex items-center justify-center">
        <div className="text-stone-500">Loading mock API...</div>
      </div>
    );
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/owner" element={<OwnerPanelRoute />} />
        <Route path="/track/:token" element={<CustomerTrackerRoute />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default function App() {
  return <AppRoutes />;
}