import { useEffect, useState } from 'react';

export default function App() {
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
          <div className="p-4 rounded-xl border border-stone-200 bg-stone-50 text-left">
            <h2 className="font-semibold text-stone-900 mb-1">Owner Panel</h2>
            <p className="text-xs text-stone-500">Tablet-first kitchen view for live order confirmations.</p>
          </div>
          <div className="p-4 rounded-xl border border-stone-200 bg-stone-50 text-left">
            <h2 className="font-semibold text-stone-900 mb-1">Customer Tracker</h2>
            <p className="text-xs text-stone-500">Mobile-first timeline with live spoken updates.</p>
          </div>
        </div>
      </div>
    </div>
  );
}

