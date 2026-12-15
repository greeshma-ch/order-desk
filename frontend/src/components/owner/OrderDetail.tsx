// Order Detail Panel Component - Non-blocking Drawer
import { useState, useMemo, useEffect, useRef, useCallback } from 'react';
import { cn } from '../../utils';
import { LanguageBadge } from '../shared';
import { formatINR } from '../../utils';
import { Play, Pause, MapPin, PhoneCall, FileAudio, MessageSquare, Mic, Volume2, Send, RefreshCw, Wand2, ShoppingBag, X } from 'lucide-react';
import type { OrderSummary, OrderDetail as OrderDetailType, LanguageCode } from '../../types/api';

interface OrderDetailProps {
  order: OrderDetailType | OrderSummary | null;
  onAction: (action: string, data?: Record<string, unknown>) => void;
  onSendConfirmation: () => void;
  onClose: () => void;
  className?: string;
}

const CHANNEL_ICONS: Record<string, React.ReactNode> = {
  WHATSAPP_VOICE: <FileAudio className="w-5 h-5 text-emerald-400" />,
  WHATSAPP_TEXT: <MessageSquare className="w-5 h-5 text-teal-400" />,
  PHONE_CALL: <PhoneCall className="w-5 h-5 text-blue-400" />,
  SIMULATOR: <Mic className="w-5 h-5 text-amber-400" />,
};

// Drawer content as separate component to avoid re-render issues
function OrderDetailContent({
  order,
  onAction,
  onSendConfirmation
}: Omit<OrderDetailProps, 'onClose'>) {
  const [playingSource, setPlayingSource] = useState<'customer' | 'reply' | null>(null);
  const [audioProgress, setAudioProgress] = useState(0);
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const recordingIntervalRef = useRef<ReturnType<typeof setInterval>>();
  const [ownerSpeakLang, setOwnerSpeakLang] = useState<LanguageCode>('hinglish');
  const [selectedTemplateId, setSelectedTemplateId] = useState('tpl-20m');
  const [customOwnerNote, setCustomOwnerNote] = useState('');
  const [isAiSynthesizing, setIsAiSynthesizing] = useState(false);
  const [showActionModal, setShowActionModal] = useState<{ action: string; data?: Record<string, unknown> } | null>(null);

  // Recording timer effect
  useEffect(() => {
    if (isRecording) {
      recordingIntervalRef.current = setInterval(() => setRecordingSeconds(s => s + 1), 1000);
    } else {
      if (recordingIntervalRef.current) clearInterval(recordingIntervalRef.current);
      setRecordingSeconds(0);
    }
    return () => {
      if (recordingIntervalRef.current) clearInterval(recordingIntervalRef.current);
    };
  }, [isRecording]);

  // Mock waveform data
  const mockWaveform = useMemo(() => Array.from({ length: 26 }, () => Math.floor(Math.random() * 80) + 20), []);

  // Safe access to order properties - order is guaranteed non-null by parent component
  const items = order?.items ?? [];
  const subtotal = items.reduce((sum, item) => sum + (item.quantity ?? 0) * (item.unit_price ?? 0), 0);
  const deliveryFee = 25;
  const total = subtotal + deliveryFee;

  // Type guard: check if order has customer property (OrderDetail)
  const isDetailedOrder = (o: OrderDetailType | OrderSummary | null): o is OrderDetailType => {
    return !!o && 'customer' in o;
  };

  const customerName = isDetailedOrder(order) && order.customer?.display_name
    ? order.customer.display_name
    : order?.customer_name ?? 'Unknown Customer';
  const customerPhone = isDetailedOrder(order) && order.customer?.phone_masked
    ? order.customer.phone_masked
    : order?.customer_phone ?? '';
  const customerLang = order?.language ?? 'en';

  const togglePlayAudio = useCallback((sourceType: 'customer' | 'reply') => {
    if (playingSource === sourceType) {
      setPlayingSource(null);
      setAudioProgress(0);
      return;
    }
    setPlayingSource(sourceType);
    setAudioProgress(0);
    let progress = 0;
    const interval = setInterval(() => {
      progress += 4;
      if (progress >= 100) {
        clearInterval(interval);
        setPlayingSource(null);
        setAudioProgress(0);
      } else {
        setAudioProgress(progress);
      }
    }, 140);
  }, [playingSource]);

  const handleConfirmAction = () => {
    if (showActionModal) {
      onAction(showActionModal.action, showActionModal.data);
      setShowActionModal(null);
    }
  };

  return (
    <div className="flex flex-col h-full overflow-y-auto space-y-6 pb-6">
      {/* SECTION A: CUSTOMER INCOMING AUDIO & TRANSCRIPTION */}
      <div className="bg-white rounded-2xl border border-stone-200 shadow-xs overflow-hidden">
        <div className="bg-stone-900 text-white px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center">
              {order?.channel && CHANNEL_ICONS[order.channel] || CHANNEL_ICONS.WHATSAPP_VOICE}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="font-bold text-base">{customerName}</h2>
                <span className="text-xs text-stone-400 font-mono">{customerPhone}</span>
              </div>
              <div className="flex items-center gap-2 text-xs text-stone-400 mt-0.5">
                <MapPin className="w-3.5 h-3.5 text-orange-400" />
                <span>{order?.address_text || 'No address'}</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="px-3 py-1 rounded-lg bg-white/10 border border-white/15 text-xs">
              <span className="text-stone-400 mr-1.5">Language:</span>
              <LanguageBadge language={customerLang} />
            </div>
            <div className="px-3 py-1 rounded-lg bg-emerald-500/20 border border-emerald-400/30 text-xs text-emerald-300 font-semibold">
              STT: Gnani Prisma v3.0
            </div>
          </div>
        </div>

        <div className="p-6 space-y-5">
          {/* Playable Voice Note Waveform Bar */}
          <div className="p-4 rounded-2xl bg-stone-50 border border-stone-200 flex flex-col sm:flex-row items-center gap-4">
            <button
              onClick={() => togglePlayAudio('customer')}
              className={cn(
                'w-12 h-12 rounded-full flex items-center justify-center shrink-0 transition-all shadow-md',
                playingSource === 'customer'
                  ? 'bg-orange-600 text-white'
                  : 'bg-stone-900 hover:bg-orange-600 text-white'
              )}
            >
              {playingSource === 'customer' ? <Pause className="w-5 h-5" /> : <Play className="w-5 h-5 ml-0.5" />}
            </button>

            <div className="flex-1 w-full">
              <div className="flex items-center justify-between text-xs mb-1.5">
                <span className="font-semibold text-stone-900 flex items-center gap-1.5">
                  <Volume2 className="w-3.5 h-3.5 text-orange-600" />
                  Original Customer Voice Note ({order?.channel === 'WHATSAPP_TEXT' ? 'Text Readout' : 'Voice Note'})
                </span>
                <span className="font-mono text-stone-500">
                  {playingSource === 'customer' ? 'Playing Audio...' : '0:10'}
                </span>
              </div>

              <div className="h-9 flex items-center gap-1">
                {mockWaveform.map((val, idx) => {
                  const progressThreshold = (idx / mockWaveform.length) * 100;
                  const isPlayed = playingSource === 'customer' && audioProgress >= progressThreshold;
                  return (
                    <div
                      key={idx}
                      style={{ height: `${Math.max(20, val)}%` }}
                      className={cn(
                        'flex-1 rounded-full transition-all duration-150',
                        isPlayed ? 'bg-orange-600' : playingSource === 'customer' ? 'bg-orange-200' : 'bg-stone-300'
                      )}
                    />
                  );
                })}
              </div>
            </div>
          </div>

          {/* Dual Transcript Box */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-4 rounded-xl bg-amber-50/60 border border-amber-200/80">
              <div className="text-[11px] font-bold uppercase tracking-wider text-amber-900 mb-1 flex items-center justify-between">
                <span>Verbatim Transcript ({customerLang})</span>
                <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-amber-200/60">Gnani Prisma v3.0 (STT)</span>
              </div>
              <p className="text-sm font-semibold text-stone-900 leading-relaxed {getFontClassForLanguage(customerLang)}">
                {isDetailedOrder(order) ? order.transcript ?? '"Customer voice transcript will appear here"' : '"Customer voice transcript will appear here"'}
              </p>
            </div>

            <div className="p-4 rounded-xl bg-stone-50 border border-stone-202">
              <div className="text-[11px] font-bold uppercase tracking-wider text-stone-500 mb-1 flex items-center justify-between">
                <span>Semantic Kitchen Gloss (English)</span>
                <span className="text-[10px] text-emerald-700 font-semibold">Intent Verified</span>
              </div>
              <p className="text-sm text-stone-600 leading-relaxed">
                {isDetailedOrder(order) ? order.english_gloss ?? 'English translation of the order will appear here' : 'English translation of the order will appear here'}
              </p>
            </div>
          </div>

          {/* Extracted Line Items & Bill Calculation Table */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-stone-500 flex items-center gap-1.5">
                <ShoppingBag className="w-4 h-4 text-orange-600" />
                Extracted Menu Items & Modifiers
              </h3>
            </div>

            <div className="border border-stone-200 rounded-xl overflow-hidden">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-stone-50 border-b border-stone-200 text-[11px] font-bold uppercase text-stone-500">
                    <th className="py-2.5 px-4">Canonical Dish (SKU)</th>
                    <th className="py-2.5 px-3">Modifier</th>
                    <th className="py-2.5 px-3 text-center">Qty</th>
                    <th className="py-2.5 px-4 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200 text-sm">
                  {items.map((item) => (
                    <tr key={item.id} className="hover:bg-stone-50/60">
                      <td className="py-3 px-4">
                        <div className="font-semibold text-stone-900">{item.name || 'Unknown item'}</div>
                        <div className="text-[11px] font-mono text-stone-500">{item.menu_item_id} • {formatINR(item.unit_price ?? 0)}/unit</div>
                      </td>
                      <td className="py-3 px-3">
                        <span className="inline-block text-xs px-2.5 py-1 rounded-md bg-orange-50 text-orange-900 border border-orange-200 font-medium">
                          {item.modifier || 'Standard preparation'}
                        </span>
                      </td>
                      <td className="py-3 px-3">
                        <div className="flex items-center justify-center gap-2">
                          <span className="font-bold text-sm w-4 text-center">{item.quantity ?? 0}</span>
                        </div>
                      </td>
                      <td className="py-3 px-4 text-right font-bold text-stone-900">
                        {formatINR((item.quantity ?? 0) * (item.unit_price ?? 0))}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot className="bg-stone-50 border-t border-stone-200 text-xs">
                  <tr>
                    <td colSpan={3} className="py-2 px-4 text-right text-stone-500">
                      Delivery & Packaging Fee:
                    </td>
                    <td className="py-2 px-4 text-right font-semibold text-stone-900">
                      {formatINR(deliveryFee)}
                    </td>
                  </tr>
                  <tr className="border-t border-stone-200 text-sm">
                    <td colSpan={3} className="py-3 px-4 text-right font-bold text-stone-900">
                      Grand Total:
                    </td>
                    <td className="py-3 px-4 text-right font-extrabold text-base text-orange-600">
                      {formatINR(total)}
                    </td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </div>
        </div>
      </div>

      {/* SECTION B: OWNER VOICE COMMAND STUDIO & CUSTOMER REPLY PREVIEW */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Owner Voice Recording Studio */}
        <div className="lg:col-span-6 bg-white rounded-2xl border border-stone-200 p-6 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-orange-600">
                  Step 1 • Owner Confirmation
                </span>
                <h3 className="text-base font-bold text-stone-900">
                  Merchant Voice Confirmation Studio
                </h3>
              </div>
              <select
                value={ownerSpeakLang}
                onChange={(e) => setOwnerSpeakLang(e.target.value as LanguageCode)}
                className="text-xs font-semibold bg-stone-100 border border-stone-300 rounded-lg px-2.5 py-1.5"
              >
                <option value="hinglish">Owner Speaks: Hinglish</option>
                <option value="benglish">Owner Speaks: Benglish</option>
                <option value="hi">Owner Speaks: Hindi</option>
                <option value="bn">Owner Speaks: Bengali</option>
                <option value="en">Owner Speaks: English</option>
              </select>
            </div>

            {/* Push-to-Talk Microphone */}
            <div className={cn(
              'p-5 rounded-2xl border-2 transition-all flex flex-col items-center text-center mb-4',
              isRecording
                ? 'bg-rose-50/80 border-rose-500 shadow-lg shadow-rose-100'
                : 'bg-stone-50 border-dashed border-stone-300'
            )}>
              <button
                onClick={() => setIsRecording(!isRecording)}
                className={cn(
                  'w-16 h-16 rounded-full flex items-center justify-center transition-all shadow-lg mb-3',
                  isRecording
                    ? 'bg-rose-600 text-white animate-pulse scale-105'
                    : 'bg-gradient-to-br from-orange-600 to-orange-700 hover:scale-105 text-white'
                )}
              >
                <Mic className="w-7 h-7" />
              </button>

              <div className="text-xs font-bold text-stone-900">
                {isRecording ? (
                  <span className="text-rose-600 flex items-center gap-1.5 justify-center">
                    <span className="w-2 h-2 rounded-full bg-rose-600 animate-ping" />
                    Recording... 0:0{recordingSeconds}s (Click to Finish)
                  </span>
                ) : (
                  'Click Mic to Speak Confirmation in Your Own Language'
                )}
              </div>
              <p className="text-[11px] text-stone-500 mt-1 max-w-xs">
                Speak naturally (e.g., "Haan 20 minute mein jayega") — System translates into{' '}
                <strong className="text-stone-900">{customerLang}</strong> for {customerName.split(' ')[0]}.
              </p>
            </div>

            {/* Quick Voice Templates */}
            <div className="mb-4">
              <label className="block text-[11px] font-bold uppercase tracking-wider text-stone-500 mb-2">
                Or Pick 1-Tap Kitchen Voice Preset:
              </label>
              <div className="space-y-1.5">
                {[
                  { id: 'tpl-20m', label: 'Confirm • 20 Mins Delivery', desc: 'Standard confirmation with bill', text: 'Haan ji, order confirm! 20 minute mein pahunch jayega.' },
                  { id: 'tpl-swap', label: 'Item Swap / Out of Stock', desc: 'Polite voice note asking to substitute', text: 'Bhaiya ek item khatam hai, Mishti Doi bhej dein?' },
                  { id: 'tpl-pin', label: 'Confirm + Request Location', desc: 'Accepts order & asks for location pin', text: 'Order confirm! WhatsApp pe location pin bhej dijiye.' },
                ].map((tpl) => (
                  <button
                    key={tpl.id}
                    onClick={() => {
                      setSelectedTemplateId(tpl.id);
                      setCustomOwnerNote(tpl.text);
                    }}
                    className={cn(
                      'w-full text-left p-2.5 rounded-xl border text-xs transition-all flex items-center justify-between',
                      selectedTemplateId === tpl.id
                        ? 'bg-orange-50/90 border-orange-600 text-stone-900'
                        : 'bg-stone-50 border-stone-200 hover:bg-stone-100'
                    )}
                  >
                    <div>
                      <div className="font-bold">{tpl.label}</div>
                      <div className="text-[11px] text-stone-500">{tpl.desc}</div>
                    </div>
                    <Wand2 className="w-4 h-4 text-orange-600 shrink-0" />
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Owner Editable Transcript Box */}
          <div>
            <div className="flex items-center justify-between text-[11px] font-semibold text-stone-500 mb-1">
              <span>Owner's Spoken Confirmation ({ownerSpeakLang}):</span>
              <button
                onClick={() => {
                  setIsAiSynthesizing(true);
                  setTimeout(() => setIsAiSynthesizing(false), 550);
                }}
                className="text-orange-600 hover:underline flex items-center gap-1"
              >
                <RefreshCw className="w-3 h-3" /> Re-Translate
              </button>
            </div>
            <textarea
              rows={2}
              value={customOwnerNote}
              onChange={(e) => setCustomOwnerNote(e.target.value)}
              className="w-full rounded-xl border border-stone-300 bg-stone-50 p-2.5 text-xs font-medium text-stone-900 focus:outline-none focus:border-orange-600"
              placeholder="Owner's confirmation will appear here after recording or template selection..."
            />
          </div>
        </div>

        {/* Right: Customer Reply Preview */}
        <div className="lg:col-span-6 bg-white rounded-2xl border border-stone-200 p-6 shadow-xs flex flex-col justify-between relative overflow-hidden">
          {isAiSynthesizing && (
            <div className="absolute inset-0 bg-white/80 backdrop-blur-xs z-10 flex flex-col items-center justify-center gap-2">
              <RefreshCw className="w-6 h-6 text-orange-600 animate-spin" />
              <span className="text-xs font-bold text-stone-900">
                Synthesizing TTS in {customerLang}...
              </span>
            </div>
          )}

          <div>
            <div className="flex items-center justify-between mb-4">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">
                  Step 2 • Customer Reply Preview
                </span>
                <h3 className="text-base font-bold text-stone-900">
                  Customer Hears Back in {customerLang}
                </h3>
              </div>
              <LanguageBadge language={customerLang} />
            </div>

            {/* Simulated WhatsApp Outgoing Bubble Preview */}
            <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-200 space-y-3 mb-4 shadow-2xs">
              <div className="flex items-center justify-between text-[11px] text-emerald-900 font-semibold">
                <span className="flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-emerald-600" />
                  WhatsApp Voice Note + Text Preview
                </span>
                <span>To: {customerName}</span>
              </div>

              {/* Playable Synthesized TTS Voice Note */}
              <div className="p-3 rounded-xl bg-white border border-emerald-200 flex items-center gap-3">
                <button
                  onClick={() => togglePlayAudio('reply')}
                  className="w-10 h-10 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white flex items-center justify-center shrink-0 shadow-xs"
                >
                  {playingSource === 'reply' ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4 ml-0.5" />}
                </button>
                <div className="flex-1 min-w-0">
                  <div className="text-[11px] font-bold text-emerald-950 flex items-center justify-between">
                    <span>TTS Reply ({customerLang})</span>
                    <span className="font-mono text-[10px] text-emerald-700">Gnani Timbre (TTS)</span>
                  </div>
                  <div className="text-[11px] text-stone-500 truncate mt-0.5">
                    {isDetailedOrder(order) ? order.customer_reply ?? 'Customer reply preview will appear here after owner confirms' : 'Customer reply preview will appear here after owner confirms'}
                  </div>
                </div>
              </div>

              {/* Companion Localized Text Message */}
              <div className="p-3 rounded-xl bg-white/90 border border-emerald-200/80 text-xs text-stone-900 whitespace-pre-line leading-relaxed font-medium">
                {isDetailedOrder(order) ? order.customer_reply_text ?? 'Text message preview will appear here' : 'Text message preview will appear here'}
              </div>
            </div>
          </div>

          {/* Primary Dispatch CTA */}
          <div className="pt-2">
            <button
              onClick={onSendConfirmation}
              disabled={isDetailedOrder(order) && order.status !== 'AWAITING_OWNER'}
              className="w-full py-3.5 px-5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700 text-white font-bold text-sm shadow-lg shadow-emerald-900/20 flex items-center justify-center gap-2.5 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Send className="w-4 h-4" />
              <span>
                Send {customerLang} Voice Note & {formatINR(total)} Bill on WhatsApp
              </span>
            </button>
          </div>
        </div>
      </div>

      {/* Action Modal */}
      {showActionModal && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full border border-stone-200 shadow-2xl">
            <div className="p-6 space-y-4">
              <h3 className="font-bold text-lg text-stone-900">Confirm Action</h3>
              <p className="text-stone-600">
                Are you sure you want to {showActionModal.action.replace('_', ' ')} for order {String(showActionModal.data?.orderId ?? '')}?
              </p>
              <div className="flex justify-end gap-3 pt-2">
                <button onClick={() => setShowActionModal(null)} className="btn-secondary">
                  Cancel
                </button>
                <button onClick={handleConfirmAction} className="btn-danger">
                  Confirm
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// Main OrderDetail component - renders as a non-blocking drawer
export function OrderDetail({
  order,
  onAction,
  onSendConfirmation,
  onClose,
  className
}: OrderDetailProps) {
  if (!order) {
    return (
      <div className={cn('fixed inset-0 z-50 flex items-center justify-center', className)}>
        <div className="bg-white rounded-3xl max-w-4xl w-full h-[90vh] max-h-[90vh] shadow-2xl border border-stone-200 flex flex-col">
          <div className="p-4 border-b border-stone-200 flex items-center justify-between">
            <h2 className="font-bold text-lg text-stone-900">Order Details</h2>
            <button onClick={onClose} className="w-8 h-8 rounded-lg bg-stone-100 hover:bg-stone-200 text-stone-600 flex items-center justify-center transition-colors">
              <X className="w-5 h-5" />
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-8 flex items-center justify-center">
            <div className="text-center text-stone-500">
              <p>No order selected</p>
              <p className="text-xs mt-1">Click an order from the board to view details</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={cn('fixed inset-0 z-50', className)}>
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden="true"
      />
      {/* Drawer */}
      <div className="absolute right-0 top-0 bottom-0 w-full max-w-4xl shadow-2xl bg-white flex flex-col animate-slide-in-right">
        <OrderDetailContent
          order={order}
          onAction={onAction}
          onSendConfirmation={onSendConfirmation}
        />
      </div>
    </div>
  );
}

export { OrderDetailContent };