// Customer Tracker Page Component
import { useTrack } from '../api/client';
import { StatusBadge } from '../components/shared';
import type { OrderStatus } from '../types/api';
import { AlertCircle, MapPin, RefreshCw, VolumeX } from 'lucide-react';

const ORDER_STATUSES: OrderStatus[] = [
  'AWAITING_OWNER',
  'CONFIRMED',
  'PREPARING',
  'ALMOST_READY',
  'READY',
  'OUT_FOR_DELIVERY',
  'COMPLETED',
  'CANCELLED',
  'REJECTED',
  'CUSTOMER_CHOICE',
  'NEEDS_HUMAN',
];

interface CustomerTrackerProps {
  token: string;
}

export function CustomerTracker({ token }: CustomerTrackerProps) {
  const { data, isLoading, error, refetch } = useTrack(token);

  if (isLoading) {
    return (
      <main className="min-h-screen bg-stone-50 p-4" aria-label="Loading order">
        <div className="max-w-md mx-auto space-y-4">
          <div className="h-8 w-1/2 rounded bg-stone-200 animate-pulse" />
          <div className="h-32 rounded-2xl bg-stone-200 animate-pulse" />
        </div>
      </main>
    );
  }

  if (error || !data) {
    return (
      <main className="min-h-screen bg-stone-50 flex items-center justify-center p-4">
        <section className="max-w-sm w-full rounded-2xl border border-stone-200 bg-white p-8 text-center" role="alert">
          <AlertCircle className="w-12 h-12 text-rose-600 mx-auto mb-4" aria-hidden="true" />
          <h1 className="text-lg font-bold text-stone-900 mb-2">Unable to Load Order</h1>
          <p className="text-stone-600 mb-6">This tracking link may be invalid or expired.</p>
          <button className="btn-primary" onClick={() => refetch()}>Try Again</button>
        </section>
      </main>
    );
  }

  const status = ORDER_STATUSES.includes(data.status as OrderStatus)
    ? data.status as OrderStatus
    : 'NEEDS_HUMAN';

  // Safe access to optional fields
  const addressText = data.address_text ?? '';
  const deliveryEtaMinutes = data.delivery_eta_minutes ?? null;
  const etaReadyAt = data.eta_ready_at ?? null;
  const riderName = data.rider_name ?? '';
  const timeline = data.timeline ?? [];
  const voiceMessageUrls = data.voice_message_urls ?? [];

  return (
    <main className="min-h-screen bg-stone-50 p-4">
      <div className="max-w-md mx-auto">
        <header className="mb-4">
          <h1 className="font-bold text-stone-900">Order Tracker</h1>
          <p className="text-sm text-stone-600">Order #{data.order_id}</p>
        </header>

        <section className="rounded-2xl border border-stone-200 bg-white p-4 mb-4" aria-label="Order status">
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-semibold text-stone-900">Current status</h2>
            <StatusBadge status={status} size="md" />
          </div>
          <p className="mt-3 text-sm text-stone-600 capitalize">{data.mode}</p>
          {addressText && (
            <p className="mt-2 flex items-start gap-2 text-sm text-stone-600">
              <MapPin className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
              <span>{addressText}</span>
            </p>
          )}
          {deliveryEtaMinutes != null && (
            <p className="mt-3 text-sm text-stone-700">
              Delivery estimate: <span className="font-semibold">{deliveryEtaMinutes} minutes</span>
            </p>
          )}
          {etaReadyAt && (
            <p className="mt-1 text-sm text-stone-700">
              Ready by {new Date(etaReadyAt).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true })}
            </p>
          )}
          {riderName && <p className="mt-1 text-sm text-stone-700">Rider: {riderName}</p>}
        </section>

        <section className="rounded-2xl border border-stone-200 bg-white p-4 mb-4">
          <h2 className="font-bold text-stone-900 mb-3">Order Timeline</h2>
          {timeline.length > 0 ? (
            <ol className="space-y-4">
              {timeline.map((event, index) => (
                <li key={`${event.event_type}-${event.at}-${index}`} className="border-l-2 border-emerald-500 pl-3">
                  <p className="text-sm font-medium text-stone-900">{event.description}</p>
                  <time className="text-xs text-stone-600" dateTime={event.at}>
                    {new Date(event.at).toLocaleString('en-IN')}
                  </time>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-sm text-stone-600">No timeline updates yet.</p>
          )}
        </section>

        <section className="rounded-2xl border border-stone-200 bg-white p-4 mb-4">
          <h2 className="font-bold text-stone-900 mb-3">Voice Updates</h2>
          {voiceMessageUrls.length > 0 ? (
            <ul className="space-y-3">
              {voiceMessageUrls.map((url, index) => {
                // Construct full audio URL: backend origin (VITE_API_BASE_URL without /api) + relative path
                const apiBase = import.meta.env.VITE_API_BASE_URL || '/api';
                const backendOrigin = apiBase.replace(/\/api$/, '');
                const audioSrc = `${backendOrigin}${url}`;
                return (
                  <li key={`${url}-${index}`}>
                    <audio controls preload="none" src={audioSrc} className="w-full">
                      Your browser does not support audio playback.
                    </audio>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-sm text-stone-600 flex items-center gap-2">
              <VolumeX className="w-4 h-4 shrink-0" aria-hidden="true" />
              No voice updates yet
            </p>
          )}
        </section>

        <button
          className="w-full py-2.5 rounded-xl bg-white border border-stone-200 text-stone-700 font-semibold flex items-center justify-center gap-2"
          onClick={() => refetch()}
        >
          <RefreshCw className="w-4 h-4" aria-hidden="true" />
          Refresh Status
        </button>
      </div>
    </main>
  );
}
