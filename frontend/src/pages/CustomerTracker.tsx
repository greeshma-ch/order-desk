// Customer Tracker Page Component
import { useState, useEffect, useMemo } from 'react';
import { StatusBadge, LanguageBadge, ChannelBadge, ETARing, Timeline, VoiceMessageCard, HoldToTalk } from '../components/shared';
import { cn, maskPhone } from '../utils';
import type { TrackResponse, OrderStatus, LanguageCode, TrackTimelineEvent, TrackMessage } from '../types/api';
import { MapPin, FileAudio, CheckCircle, AlertCircle, XCircle, Globe, ChevronDown, ChevronUp, RefreshCw } from 'lucide-react';

const STATUS_ORDER: OrderStatus[] = [
  'AWAITING_OWNER',
  'CONFIRMED',
  'PREPARING',
  'ALMOST_READY',
  'READY',
  'OUT_FOR_DELIVERY',
  'COMPLETED',
];

interface CustomerTrackerProps {
  token: string;
}

export function CustomerTracker({ token }: CustomerTrackerProps) {
  const [trackData, setTrackData] = useState<TrackResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeLanguage, setActiveLanguage] = useState<LanguageCode>('en');
  const [showLanguageMenu, setShowLanguageMenu] = useState(false);

  // Simulated mock data for development
  const mockTrackData = useMemo((): TrackResponse => {
    const now = new Date();
    const etaMinutes = 22;
    const startedAt = new Date(now.getTime() - 8 * 60 * 1000);
    const readyAt = new Date(now.getTime() + 15 * 60 * 1000);

    const order = {
      id: 'ORD-20261108-0042',
      business_id: 'biz-001',
      customer_id: 'cust-001',
      channel: 'WHATSAPP_VOICE' as const,
      status: 'PREPARING' as OrderStatus,
      items: [
        { id: '1', menu_item_id: 'sku-mishti-doi', name: 'Mishti Doi (Earthen Pot)', quantity: 2, unit_price: 80, modifier: 'Chilled, earthen pot' },
        { id: '2', menu_item_id: 'sku-chicken-roll', name: 'Chicken Kathi Roll', quantity: 1, unit_price: 120, modifier: 'Extra spicy' },
      ],
      mode: 'delivery' as const,
      address_text: 'House 42, Sector 7, Agartala, Tripura 799001',
      requested_at: startedAt.toISOString(),
      confirmed_at: new Date(startedAt.getTime() + 2 * 60 * 1000).toISOString(),
      preparing_at: new Date(startedAt.getTime() + 5 * 60 * 1000).toISOString(),
      ready_at: undefined,
      out_for_delivery_at: undefined,
      delivered_at: undefined,
      eta_ready_at: readyAt.toISOString(),
      delivery_eta_minutes: etaMinutes,
      delivery_eta_at: readyAt.toISOString(),
      rider_name: undefined,
      language: 'hinglish' as LanguageCode,
      created_at: startedAt.toISOString(),
      updated_at: now.toISOString(),
      customer_name: 'Rahul Sharma',
      customer_phone: maskPhone('919876543210'),
      total_amount: 345,
    };

    const timeline: TrackTimelineEvent[] = [
      { status: 'AWAITING_OWNER', timestamp: startedAt.toISOString(), actor: 'customer', note: 'Order placed via WhatsApp voice' },
      { status: 'CONFIRMED', timestamp: new Date(startedAt.getTime() + 2 * 60 * 1000).toISOString(), actor: 'owner', note: 'Kitchen confirmed: "Haan ji, 20 minute mein jayega"' },
      { status: 'PREPARING', timestamp: new Date(startedAt.getTime() + 5 * 60 * 1000).toISOString(), actor: 'owner', note: 'Kitchen started preparing' },
    ];

    const messages: TrackMessage[] = [
      {
        id: 'msg-1',
        order_id: 'ORD-20261108-0042',
        party: 'owner' as const,
        direction: 'out' as const,
        channel: 'WHATSAPP_VOICE',
        text: 'Haan ji, order confirm! 20 minute mein pahunch jayega. Total: ₹345.',
        content_text: 'Haan ji, order confirm! 20 minute mein pahunch jayega. Total: ₹345.',
        audio_ref: '/mock-audio/confirmation-hinglish.wav',
        audio_url: '/mock-audio/confirmation-hinglish.wav',
        language: 'hinglish',
        at: new Date(startedAt.getTime() + 2 * 60 * 1000).toISOString(),
        created_at: new Date(startedAt.getTime() + 2 * 60 * 1000).toISOString(),
        is_read: true,
        duration_seconds: 6,
      },
      {
        id: 'msg-2',
        order_id: 'ORD-20261108-0042',
        party: 'owner' as const,
        direction: 'out' as const,
        channel: 'WHATSAPP_VOICE',
        text: 'Bhaiya, khana ready hai! 5 minute mein nikal raha hai delivery boy.',
        content_text: 'Bhaiya, khana ready hai! 5 minute mein nikal raha hai delivery boy.',
        audio_ref: '/mock-audio/ready-hinglish.wav',
        audio_url: '/mock-audio/ready-hinglish.wav',
        language: 'hinglish',
        at: new Date(now.getTime() + 10 * 60 * 1000).toISOString(),
        created_at: new Date(now.getTime() + 10 * 60 * 1000).toISOString(),
        is_read: false,
        duration_seconds: 5,
      },
    ];

    return {
      order,
      timeline,
      messages,
      eta_minutes: etaMinutes,
      rider_name: undefined,
      can_reply: true,
      reply_expires_at: new Date(now.getTime() + 30 * 60 * 1000).toISOString(),
    };
  }, []);

  // Fetch track data (simulated with mock for now)
  useEffect(() => {
    const fetchTrack = async () => {
      setIsLoading(true);
      setError(null);
      try {
        // In production: const response = await fetch(`/api/track/${token}`);
        // const data = await response.json();
        // Simulate network delay
        await new Promise(resolve => setTimeout(resolve, 600));
        setTrackData(mockTrackData);
        setActiveLanguage(mockTrackData.order.language);
      } catch {
        setError('Failed to load order. Please check your link.');
      } finally {
        setIsLoading(false);
      }
    };

    fetchTrack();
  }, [token, mockTrackData]);

  const handleLanguageChange = (lang: LanguageCode) => {
    setActiveLanguage(lang);
    setShowLanguageMenu(false);
    // In production: update backend with new language preference
  };

  const formatTimeDisplay = (iso: string) => {
    return new Date(iso).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true });
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-stone-50 flex flex-col">
        <div className="bg-white border-b border-stone-200 px-4 py-3">
          <div className="max-w-md mx-auto">
            <div className="h-6 bg-stone-200 rounded animate-pulse w-1/3 mb-2" />
            <div className="h-4 bg-stone-200 rounded animate-pulse w-1/2" />
          </div>
        </div>
        <div className="flex-1 p-4 max-w-md mx-auto w-full">
          <div className="space-y-4">
            {[1, 2, 3].map(i => (
              <div key={i} className="h-32 bg-stone-200 rounded-2xl animate-pulse" />
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (error || !trackData) {
    return (
      <div className="min-h-screen bg-stone-50 flex items-center justify-center p-4">
        <div className="bg-white rounded-2xl border border-stone-200 p-8 text-center max-w-sm w-full">
          <AlertCircle className="w-12 h-12 text-rose-500 mx-auto mb-4" />
          <h2 className="text-lg font-bold text-stone-900 mb-2">Unable to Load Order</h2>
          <p className="text-stone-500 mb-6">{error || 'Invalid or expired tracking link'}</p>
          <button className="btn-primary" onClick={() => window.location.reload()}>
            Try Again
          </button>
        </div>
      </div>
    );
  }

  const { order, messages } = trackData;
  const isActive = ['AWAITING_OWNER', 'CONFIRMED', 'PREPARING', 'ALMOST_READY', 'READY', 'OUT_FOR_DELIVERY'].includes(order.status);
  const isCompleted = order.status === 'COMPLETED';
  const isCancelled = ['CANCELLED', 'REJECTED'].includes(order.status);

  return (
    <div className="min-h-screen bg-stone-50 flex flex-col">
      {/* Top Bar */}
      <header className="bg-white/80 backdrop-blur-md border-b border-stone-200 px-4 py-3 sticky top-0 z-20">
        <div className="max-w-md mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-orange-100 flex items-center justify-center">
              <FileAudio className="w-5 h-5 text-orange-600" />
            </div>
            <div>
              <h1 className="font-bold text-stone-900 text-sm">Order Tracker</h1>
              <p className="text-[11px] text-stone-500 font-mono">#{order.id}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {/* Language Selector */}
            <div className="relative">
              <button
                onClick={() => setShowLanguageMenu(!showLanguageMenu)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-stone-100 border border-stone-200 text-sm font-semibold text-stone-700"
              >
                <Globe className="w-4 h-4" />
                <span>{activeLanguage.toUpperCase()}</span>
                {showLanguageMenu ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </button>
              {showLanguageMenu && (
                <div className="absolute right-0 top-full mt-1.5 bg-white border border-stone-200 rounded-xl shadow-lg py-1 z-10 min-w-[140px]">
                  {[
                    { code: 'en', label: 'English' },
                    { code: 'hinglish', label: 'Hinglish' },
                    { code: 'benglish', label: 'Benglish' },
                    { code: 'hi', label: 'हिंदी' },
                    { code: 'bn', label: 'বাংলা' },
                  ].map((lang) => (
                    <button
                      key={lang.code}
                      onClick={() => handleLanguageChange(lang.code as LanguageCode)}
                      className={cn(
                        'w-full text-left px-4 py-2 text-sm font-medium transition-colors',
                        activeLanguage === lang.code
                          ? 'bg-orange-50 text-orange-700'
                          : 'text-stone-700 hover:bg-stone-50'
                      )}
                    >
                      {lang.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 p-4 max-w-md mx-auto w-full overflow-y-auto">
        {/* Order Header Card */}
        <div className="bg-white rounded-2xl border border-stone-200 p-4 mb-4 shadow-xs">
          <div className="flex items-start justify-between gap-3 mb-3">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <h2 className="font-bold text-stone-900">{order.customer_name}</h2>
                <ChannelBadge channel={order.channel} />
              </div>
              <p className="text-sm text-stone-500 font-mono">{order.customer_phone}</p>
            </div>
            <StatusBadge status={order.status} size="md" />
          </div>

          <div className="flex items-center gap-2 text-sm text-stone-600 mb-3">
            <MapPin className="w-4 h-4 text-orange-500 shrink-0" />
            <span className="truncate">{order.address_text}</span>
          </div>

          <div className="pt-3 border-t border-stone-200">
            <div className="flex items-center justify-between text-sm">
              <span className="text-stone-500">Total</span>
              <span className="font-bold text-lg text-stone-900">₹{order.total_amount}</span>
            </div>
            <div className="flex items-center justify-between text-sm mt-1">
              <span className="text-stone-500">{order.items.length} items</span>
              <span className="font-medium text-stone-700">{order.items.reduce((s, i) => s + i.quantity, 0)} pcs</span>
            </div>
          </div>
        </div>

        {/* ETA Ring */}
        {isActive && order.delivery_eta_minutes && (
          <div className="mb-4">
            <ETARing
              etaMinutes={order.delivery_eta_minutes}
              size={160}
              strokeWidth={8}
              className="mx-auto"
            />
            {order.delivery_eta_at && (
              <p className="text-center text-sm text-stone-500 mt-2">
                Expected by <span className="font-semibold text-stone-900">{formatTimeDisplay(order.delivery_eta_at)}</span>
              </p>
            )}
          </div>
        )}

        {isCompleted && (
          <div className="mb-4 text-center p-4 bg-emerald-50 rounded-2xl border border-emerald-200">
            <CheckCircle className="w-12 h-12 text-emerald-600 mx-auto mb-2" />
            <h3 className="font-bold text-emerald-900">Delivered!</h3>
            <p className="text-emerald-700 mt-1">Your order has been delivered. Enjoy your meal!</p>
            {order.delivered_at && (
              <p className="text-sm text-emerald-600 mt-2">Delivered at {formatTimeDisplay(order.delivered_at)}</p>
            )}
          </div>
        )}

        {isCancelled && (
          <div className="mb-4 text-center p-4 bg-rose-50 rounded-2xl border border-rose-200">
            <XCircle className="w-12 h-12 text-rose-600 mx-auto mb-2" />
            <h3 className="font-bold text-rose-900">
              {order.status === 'CANCELLED' ? 'Order Cancelled' : 'Order Rejected'}
            </h3>
            <p className="text-rose-700 mt-1">Please contact the kitchen for more details.</p>
          </div>
        )}

        {/* Status Timeline */}
        <div className="mb-4">
          <h3 className="font-bold text-stone-900 mb-3">Order Timeline</h3>
          <Timeline
            currentStatus={order.status}
            steps={STATUS_ORDER}
            className="bg-white rounded-2xl border border-stone-200 p-4 shadow-xs"
          />
        </div>

        {/* Voice Messages */}
        {messages.length > 0 && (
          <div className="mb-4">
            <h3 className="font-bold text-stone-900 mb-3 flex items-center justify-between">
              Voice Messages
              <LanguageBadge language={activeLanguage} size="sm" />
            </h3>
            <div className="space-y-2">
              {messages.map((message) => (
                <VoiceMessageCard
                  key={message.id}
                  audioUrl={message.audio_url || ''}
                  caption={message.content_text || message.text || ''}
                  language={message.language}
                  timestamp={message.created_at || message.at}
                  className="bg-white rounded-2xl border border-stone-200 p-3 shadow-xs"
                />
              ))}
            </div>
          </div>
        )}

        {/* Hold-to-Talk Voice Order */}
        {trackData.can_reply && isActive && (
          <div className="mb-4">
            <HoldToTalk
              onRecordingComplete={(blob) => {
                console.log('Recording complete', blob);
              }}
              language={activeLanguage}
              className="bg-white rounded-2xl border border-stone-200 p-4 shadow-xs"
            />
            <p className="text-center text-xs text-stone-500 mt-2">
              Hold to record your voice order in {activeLanguage}. Max 60 seconds.
            </p>
          </div>
        )}

        {trackData.can_reply && !isActive && (
          <div className="mb-4 p-4 bg-amber-50 rounded-2xl border border-amber-200 text-center">
            <AlertCircle className="w-6 h-6 text-amber-600 mx-auto mb-2" />
            <p className="text-sm text-amber-900">
              Voice replies are only available while the kitchen is preparing your order.
            </p>
          </div>
        )}

        {/* Order Items */}
        <div className="bg-white rounded-2xl border border-stone-200 p-4 shadow-xs">
          <h3 className="font-bold text-stone-900 mb-3">Your Order</h3>
          <div className="space-y-2">
            {order.items.map((item) => (
              <div key={item.id} className="flex items-center justify-between py-2 border-b border-stone-100 last:border-0">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-orange-100 flex items-center justify-center">
                    <FileAudio className="w-5 h-5 text-orange-600" />
                  </div>
                  <div>
                    <p className="font-medium text-stone-900">{item.name}</p>
                    <p className="text-xs text-stone-500 {getFontClassForLanguage(activeLanguage)}">{item.modifier}</p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="font-bold text-stone-900">{item.quantity}x ₹{item.unit_price}</p>
                  <p className="text-xs text-stone-500">₹{item.quantity * item.unit_price}</p>
                </div>
              </div>
            ))}
            <div className="flex items-center justify-between pt-2 border-t border-stone-200">
              <span className="font-medium text-stone-700">Total</span>
              <span className="font-bold text-lg text-stone-900">₹{order.total_amount}</span>
            </div>
          </div>
        </div>
      </main>

      {/* Bottom Refresh */}
      <div className="bg-white/80 backdrop-blur-md border-t border-stone-200 px-4 py-3">
        <div className="max-w-md mx-auto">
          <button
            className="w-full py-2.5 rounded-xl bg-stone-100 hover:bg-stone-200 text-stone-700 font-semibold flex items-center justify-center gap-2"
            onClick={() => window.location.reload()}
          >
            <RefreshCw className="w-4 h-4" />
            Refresh Status
          </button>
        </div>
      </div>
    </div>
  );
}