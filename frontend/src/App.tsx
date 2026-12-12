// Main App Component with Routing
import { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useParams } from 'react-router-dom';
import { OwnerPanel } from './pages/OwnerPanel';
import { CustomerTracker } from './pages/CustomerTracker';
import { ErrorBoundary } from './components/shared/ErrorBoundary';
import { ConnectionBanner } from './components/shared/ConnectionBanner';
import { ToastProvider } from './components/shared/Toast';

// MSW Worker - only enable in development (not in test environment)
let workerReady = false;
let workerStartPromise: Promise<void> | null = null;

// In test environment (vitest), skip worker and mark as ready
const isTestEnv = import.meta.env.VITEST || import.meta.env.MODE === 'test';
const shouldUseMocks = import.meta.env.VITE_USE_MOCKS !== 'false';

if (import.meta.env.DEV && shouldUseMocks && !isTestEnv && typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
  workerStartPromise = import('./mocks/browser')
    .then(({ worker }) => {
      return worker.start({
        onUnhandledRequest: 'bypass',
      })
        .then(() => {
          workerReady = true;
          console.log('[MSW] Service worker started successfully');
        })
        .catch((err) => {
          console.error('[MSW] Failed to start service worker:', err);
          // Mark as ready anyway to prevent infinite loading
          workerReady = true;
        });
    })
    .catch((err) => {
      console.error('[MSW] Failed to import worker:', err);
      workerReady = true;
    });
} else if (isTestEnv) {
  workerReady = true;
}

function HomePage() {
  const [health, setHealth] = useState<string>('checking...');
  const [latestOrderToken, setLatestOrderToken] = useState<string | null>(null);
  const [isPlacingOrder, setIsPlacingOrder] = useState(false);
  const [placeOrderError, setPlaceOrderError] = useState<string | null>(null);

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

    // Try to fetch latest order to get its tracking token
    fetch('/api/owner/orders?limit=1')
      .then((res) => res.json())
      .then((data) => {
        if (data.items && data.items.length > 0) {
          const order = data.items[0];
          // Check if order has tracking_token or tracking_url
          const orderWithTracking = order as { tracking_token?: string; tracking_url?: string };
          if (orderWithTracking.tracking_token) {
            setLatestOrderToken(orderWithTracking.tracking_token);
          } else if (orderWithTracking.tracking_url) {
            // Extract token from URL if present
            const match = orderWithTracking.tracking_url.match(/\/track\/([^/]+)/);
            if (match) setLatestOrderToken(match[1]);
          }
        }
      })
      .catch(() => {
        // No orders or API error - will show "Place Test Order" form
      });
  }, []);

  const handlePlaceTestOrder = async () => {
    setIsPlacingOrder(true);
    setPlaceOrderError(null);
    try {
      const response = await fetch('/api/customer/text', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text: 'Test order from home page',
          business_id: 1,
          lang_pref: 'hinglish'
        })
      });
      const data = await response.json();
      if (data.tracking_token) {
        setLatestOrderToken(data.tracking_token);
      } else if (data.tracking_url) {
        const match = data.tracking_url.match(/\/track\/([^/]+)/);
        if (match) setLatestOrderToken(match[1]);
      } else if (data.order_id) {
        // Fallback: try to get token from order detail
        const detailRes = await fetch(`/api/owner/orders/${data.order_id}`);
        const detail = await detailRes.json();
        if (detail.tracking_token) {
          setLatestOrderToken(detail.tracking_token);
        }
      }
    } catch {
      setPlaceOrderError('Failed to place test order. Ensure backend is running on port 8000.');
    } finally {
      setIsPlacingOrder(false);
    }
  };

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

        {latestOrderToken ? (
          <a
            href={`/track/${latestOrderToken}`}
            className="p-4 rounded-xl border border-emerald-300 bg-emerald-50 text-left hover:border-emerald-400 transition-colors block"
          >
            <h2 className="font-semibold text-stone-900 mb-1 flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              Customer Tracker (Live Order)
            </h2>
            <p className="text-xs text-stone-500">Mobile-first timeline with live spoken updates.</p>
          </a>
        ) : (
          <div className="space-y-3">
            <button
              onClick={handlePlaceTestOrder}
              disabled={isPlacingOrder}
              className="w-full p-4 rounded-xl border border-orange-300 bg-orange-50 text-left hover:border-orange-400 transition-colors flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <span className={isPlacingOrder ? 'w-5 h-5 animate-spin border-2 border-orange-600 border-t-transparent rounded-full' : ''} />
              <span className="font-semibold text-stone-900">Place Test Order</span>
            </button>
            {placeOrderError && (
              <p className="text-xs text-rose-600 text-left">{placeOrderError}</p>
            )}
            <p className="text-xs text-stone-500 text-left">
              Creates a real order via POST /api/customer/text and navigates to tracker.
            </p>
          </div>
        )}

        <div className="mt-4 pt-4 border-t border-stone-200">
          <a href="/owner" className="p-4 rounded-xl border border-stone-200 bg-stone-50 text-left hover:border-orange-300 transition-colors block">
            <h2 className="font-semibold text-stone-900 mb-1">Owner Panel</h2>
            <p className="text-xs text-stone-500">Tablet-first kitchen view for live order confirmations.</p>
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
      <ToastProvider>
        <ConnectionBanner />
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/owner" element={<OwnerPanelRoute />} />
          <Route path="/track/:token" element={<CustomerTrackerRoute />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </ToastProvider>
    </BrowserRouter>
  );
}

export default function App() {
  return <AppRoutes />;
}