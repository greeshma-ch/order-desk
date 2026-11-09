// Owner Voice Command Component
import { useState, useEffect } from 'react';
import { cn } from '../../utils';
import { Mic, Volume2, Send, X, Check, ArrowRight, Wand2, RefreshCw } from 'lucide-react';
import type { LanguageCode } from '../../types/api';

interface VoiceCommandProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (data: { intent: string; templateId?: string; customNote?: string }) => void;
  customerLanguage: LanguageCode;
  customerName: string;
  defaultLanguage?: LanguageCode;
  defaultTemplateId?: string;
}

const TEMPLATES = [
  { id: 'tpl-20m', label: 'Confirm • 20 Mins Delivery', desc: 'Standard confirmation with bill', icon: <Check className="w-4 h-4" /> },
  { id: 'tpl-swap', label: 'Item Swap / Out of Stock', desc: 'Polite voice note asking to substitute', icon: <ArrowRight className="w-4 h-4" /> },
  { id: 'tpl-pin', label: 'Confirm + Request Location', desc: 'Accepts order & asks for location pin', icon: <Wand2 className="w-4 h-4" /> },
  { id: 'tpl-delay', label: 'Delay Notification', desc: 'Informs customer of delay with new ETA', icon: <RefreshCw className="w-4 h-4" /> },
];

export function VoiceCommand({
  isOpen,
  onClose,
  onConfirm,
  customerLanguage,
  customerName,
  defaultLanguage = 'hinglish',
  defaultTemplateId = 'tpl-20m',
}: VoiceCommandProps) {
  const [currentStep, setCurrentStep] = useState<'record' | 'review' | 'sending'>('record');
  const [isRecording, setIsRecording] = useState(false);
  const [recordingTime, setRecordingTime] = useState(0);
  const [selectedLanguage, setSelectedLanguage] = useState<LanguageCode>(defaultLanguage);
  const [selectedTemplate, setSelectedTemplate] = useState(defaultTemplateId);
  const [customNote, setCustomNote] = useState('');
  const [parsedIntents, setParsedIntents] = useState<Array<{ id: string; label: string; color: string; icon: React.ReactNode }>>([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const [customerPreview, setCustomerPreview] = useState('');

  // Recording timer
  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (isRecording) {
      interval = setInterval(() => setRecordingTime(t => t + 1), 1000);
    } else {
      setRecordingTime(0);
    }
    return () => clearInterval(interval);
  }, [isRecording]);

  // Update parsed intents based on template/note
  useEffect(() => {
    const template = TEMPLATES.find(t => t.id === selectedTemplate);
    if (template && currentStep === 'review') {
      // Simulate parsing the owner's spoken confirmation
      const intents = [];
      if (template.id === 'tpl-20m') {
        intents.push({ id: 'accept', label: 'Order Accepted', color: 'bg-emerald-100 text-emerald-800', icon: <Check className="w-3.5 h-3.5" /> });
        intents.push({ id: 'prep_time', label: 'Prep Time: 20 mins', color: 'bg-blue-100 text-blue-800', icon: <Wand2 className="w-3.5 h-3.5" /> });
        intents.push({ id: 'delivery_eta', label: 'Delivery ETA: 25 mins', color: 'bg-purple-100 text-purple-800', icon: <ArrowRight className="w-3.5 h-3.5" /> });
      } else if (template.id === 'tpl-swap') {
        intents.push({ id: 'accept', label: 'Order Accepted', color: 'bg-emerald-100 text-emerald-800', icon: <Check className="w-3.5 h-3.5" /> });
        intents.push({ id: 'item_swap', label: 'Item Swap: Mishti Doi → Rasgulla', color: 'bg-amber-100 text-amber-800', icon: <ArrowRight className="w-3.5 h-3.5" /> });
        intents.push({ id: 'prep_time', label: 'Prep Time: 20 mins', color: 'bg-blue-100 text-blue-800', icon: <Wand2 className="w-3.5 h-3.5" /> });
      } else if (template.id === 'tpl-pin') {
        intents.push({ id: 'accept', label: 'Order Accepted', color: 'bg-emerald-100 text-emerald-800', icon: <Check className="w-3.5 h-3.5" /> });
        intents.push({ id: 'location_request', label: 'Request Location Pin', color: 'bg-teal-100 text-teal-800', icon: <Wand2 className="w-3.5 h-3.5" /> });
      } else if (template.id === 'tpl-delay') {
        intents.push({ id: 'delay', label: 'Delay Notice', color: 'bg-rose-100 text-rose-800', icon: <RefreshCw className="w-3.5 h-3.5" /> });
        intents.push({ id: 'delivery_eta', label: 'New ETA: 35 mins', color: 'bg-purple-100 text-purple-800', icon: <ArrowRight className="w-3.5 h-3.5" /> });
      }
      setParsedIntents(intents);
    }
  }, [selectedTemplate, currentStep]);

  // Generate customer preview based on parsed intents
  useEffect(() => {
    if (currentStep === 'review' && parsedIntents.length > 0) {
      const hasAccept = parsedIntents.some(i => i.id === 'accept');
      const hasItemSwap = parsedIntents.some(i => i.id === 'item_swap');
      const hasLocationRequest = parsedIntents.some(i => i.id === 'location_request');
      const hasDelay = parsedIntents.some(i => i.id === 'delay');

      let preview = '';
      if (customerLanguage === 'hinglish') {
        if (hasDelay) {
          preview = 'Bhaiya, thoda delay hai — naya ETA 35 minute. Sorry for the wait!';
        } else if (hasItemSwap) {
          preview = 'Haan ji, order confirm! Ek item swap kiya — Mishti Doi ki jagah Rasgulla bhej rahe hain. 20 minute mein pahunch jayega.';
        } else if (hasLocationRequest) {
          preview = 'Order confirm! WhatsApp pe location pin bhej dijiye. 20 minute mein pahunch jayega.';
        } else if (hasAccept) {
          preview = 'Haan ji, order confirm! 20 minute mein pahunch jayega. Total: ₹180.';
        }
      } else if (customerLanguage === 'benglish') {
        if (hasDelay) {
          preview = 'Bhaiya, ekta delay hoeche — notun ETA 35 minute. Sorry!';
        } else if (hasItemSwap) {
          preview = 'Haan, order confirm! Ekta item swap korlam — Mishti Doi-r jonno Rasgulla pathacchi. 20 minute-e pabe.';
        } else if (hasLocationRequest) {
          preview = 'Order confirm! WhatsApp-e location pin pathao. 20 minute-e pabe.';
        } else if (hasAccept) {
          preview = 'Haan, order confirm! 20 minute-e pabe. Total: ₹180.';
        }
      } else if (customerLanguage === 'hi') {
        if (hasDelay) {
          preview = 'भाई, थोड़ा डिलीवरी है — नया ETA 35 मिनट। माफ़ करें!';
        } else if (hasItemSwap) {
          preview = 'हाँ जी, ऑर्डर कन्फर्म! एक आइटम बदला — मिष्टी दोई की जगह रसगुल्ला भेज रहे हैं। 20 मिनट में पहुँच जाएगा।';
        } else if (hasLocationRequest) {
          preview = 'ऑर्डर कन्फर्म! व्हाट्सएप पर लोकेशन पिन भेज दीजिए। 20 मिनट में पहुँच जाएगा।';
        } else if (hasAccept) {
          preview = 'हाँ जी, ऑर्डर कन्फर्म! 20 मिनट में पहुँच जाएगा। कुल: ₹180।';
        }
      } else if (customerLanguage === 'bn') {
        if (hasDelay) {
          preview = 'ভাই, একটু দেরি হচ্ছে — নতুন ETA ৩৫ মিনিট। দুঃখিত!';
        } else if (hasItemSwap) {
          preview = 'হ্যাঁ, অর্ডার কনফার্ম! একটি আইটেম বদল — মিষ্টি দইর পরিবর্তে রসগুল্লা পাঠাচ্ছি। ২০ মিনিটে পাবেন।';
        } else if (hasLocationRequest) {
          preview = 'অর্ডার কনফার্ম! ভাটসঅ্যাপে লোকেশন পিন পাঠান। ২০ মিনিটে পাবেন।';
        } else if (hasAccept) {
          preview = 'হ্যাঁ, অর্ডার কনফার্ম! ২০ মিনিটে পাবেন। মোট: ১৮০ টাকা।';
        }
      } else {
        if (hasDelay) {
          preview = 'Sorry for the delay — new ETA is 35 minutes.';
        } else if (hasItemSwap) {
          preview = 'Order confirmed! One item swapped — sending Rasgulla instead of Mishti Doi. Will arrive in 20 minutes.';
        } else if (hasLocationRequest) {
          preview = 'Order confirmed! Please send your location pin on WhatsApp. Will arrive in 20 minutes.';
        } else if (hasAccept) {
          preview = 'Order confirmed! Will arrive in 20 minutes. Total: ₹180.';
        }
      }
      setCustomerPreview(preview);
    }
  }, [parsedIntents, customerLanguage, currentStep]);

  // Reset state on open/close
  useEffect(() => {
    if (isOpen) {
      setCurrentStep('record');
      setIsRecording(false);
      setRecordingTime(0);
      setSelectedLanguage(defaultLanguage);
      setSelectedTemplate(defaultTemplateId);
      setCustomNote('');
      setParsedIntents([]);
      setCustomerPreview('');
      setIsProcessing(false);
    }
  }, [isOpen, defaultLanguage, defaultTemplateId]);

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  const handleRecordToggle = () => {
    if (isRecording) {
      setIsRecording(false);
      // Simulate ASR processing
      setIsProcessing(true);
      setTimeout(() => {
        setIsProcessing(false);
        setCurrentStep('review');
      }, 800);
    } else {
      setIsRecording(true);
      setRecordingTime(0);
    }
  };

  const handleProceedToReview = () => {
    setCurrentStep('review');
  };

  const handleBackToRecord = () => {
    setCurrentStep('record');
    setParsedIntents([]);
    setCustomNote('');
  };

  const handleConfirm = () => {
    setCurrentStep('sending');
    // Simulate sending
    setTimeout(() => {
      onConfirm({
        intent: customNote || TEMPLATES.find(t => t.id === selectedTemplate)?.label || 'Order confirmed',
        templateId: selectedTemplate,
        customNote: customNote || undefined,
      });
      onClose();
    }, 600);
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className={cn(
        'bg-white rounded-3xl max-w-2xl w-full max-h-[90vh] overflow-hidden shadow-2xl flex flex-col',
        currentStep === 'sending' && 'pointer-events-none'
      )}>
        {/* Header */}
        <div className="p-5 border-b border-stone-200 flex items-center justify-between sticky top-0 bg-white/95 backdrop-blur-sm z-10">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-orange-600">
              {currentStep === 'record' && 'Step 1 • Speak'}
              {currentStep === 'review' && 'Step 2 • Review'}
              {currentStep === 'sending' && 'Step 3 • Sending'}
            </span>
            <h2 className="text-lg font-bold text-stone-900 mt-0.5">
              {currentStep === 'record' && 'Voice Confirmation Studio'}
              {currentStep === 'review' && 'Read-Back & Confirm'}
              {currentStep === 'sending' && 'Sending to Customer...'}
            </h2>
          </div>
          <button
            onClick={onClose}
            disabled={currentStep === 'sending'}
            className="w-9 h-9 rounded-xl bg-stone-100 hover:bg-stone-200 text-stone-600 flex items-center justify-center transition-all disabled:opacity-50"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">

          {/* STEP 1: RECORD */}
          {currentStep === 'record' && (
            <div className="space-y-5">
              {/* Language Selector */}
              <div>
                <label className="block text-xs font-semibold text-stone-500 mb-2">Owner Speaks In:</label>
                <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
                  {[
                    { code: 'hinglish', label: 'Hinglish' },
                    { code: 'benglish', label: 'Benglish' },
                    { code: 'hi', label: 'Hindi' },
                    { code: 'bn', label: 'Bengali' },
                    { code: 'en', label: 'English' },
                  ].map((lang) => (
                    <button
                      key={lang.code}
                      onClick={() => setSelectedLanguage(lang.code as LanguageCode)}
                      className={cn(
                        'py-2.5 px-3 rounded-xl text-xs font-semibold transition-all border-2',
                        selectedLanguage === lang.code
                          ? 'bg-orange-50 border-orange-500 text-orange-700'
                          : 'bg-stone-50 border-stone-200 text-stone-600 hover:border-stone-300'
                      )}
                    >
                      {lang.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Push-to-Talk Microphone */}
              <div className={cn(
                'p-8 rounded-2xl border-2 transition-all flex flex-col items-center text-center',
                isRecording
                  ? 'bg-rose-50/80 border-rose-500 shadow-lg shadow-rose-100'
                  : 'bg-stone-50 border-dashed border-stone-300'
              )}>
                <button
                  onClick={handleRecordToggle}
                  disabled={isProcessing}
                  className={cn(
                    'w-24 h-24 rounded-full flex items-center justify-center transition-all shadow-xl mb-4',
                    isRecording
                      ? 'bg-rose-600 text-white animate-pulse scale-105'
                      : 'bg-gradient-to-br from-orange-600 to-orange-700 hover:scale-105 text-white'
                  )}
                >
                  {isRecording ? (
                    <>
                      <Mic className="w-8 h-8" />
                      <span className="absolute w-32 h-32 border-2 border-rose-600/30 rounded-full animate-ping" />
                    </>
                  ) : (
                    <Mic className="w-8 h-8" />
                  )}
                </button>

                <div className="text-base font-bold text-stone-900 mb-1">
                  {isRecording ? (
                    <span className="text-rose-600 flex items-center gap-2 justify-center">
                      <span className="w-2.5 h-2.5 rounded-full bg-rose-600 animate-ping" />
                      Recording... {formatTime(recordingTime)}
                    </span>
                  ) : isProcessing ? (
                    'Processing Voice...'
                  ) : (
                    'Press & Speak Your Confirmation'
                  )}
                </div>

                <p className="text-sm text-stone-500 max-w-md mx-auto">
                  {isRecording
                    ? 'Speak naturally in your language. Click again to finish.'
                    : isProcessing
                      ? 'Transcribing with Gnani Prisma v3.0 (STT)...'
                      : `Say something like: "Haan ji, 20 minute mein jayega" — System will translate to ${customerLanguage} for ${customerName.split(' ')[0]}.`}
                </p>

                {recordingTime > 0 && !isRecording && !isProcessing && (
                  <button
                    onClick={handleProceedToReview}
                    className="mt-4 px-5 py-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white font-semibold text-sm shadow-lg shadow-orange-900/20 flex items-center gap-2"
                  >
                    <ArrowRight className="w-4 h-4" />
                    Review & Confirm
                  </button>
                )}
              </div>

              {/* Quick Templates */}
              <div>
                <label className="block text-xs font-semibold text-stone-500 mb-2 flex items-center justify-between">
                  Or Use 1-Tap Kitchen Preset:
                  <span className="text-[10px] text-orange-600 font-medium">Instant, no recording needed</span>
                </label>
                <div className="space-y-2">
                  {TEMPLATES.map((tpl) => (
                    <button
                      key={tpl.id}
                      onClick={() => {
                        setSelectedTemplate(tpl.id);
                        setCustomNote('');
                        setCurrentStep('review');
                      }}
                      className={cn(
                        'w-full text-left p-3.5 rounded-xl border text-sm transition-all flex items-center gap-3',
                        selectedTemplate === tpl.id
                          ? 'bg-orange-50/90 border-orange-600 text-stone-900'
                          : 'bg-stone-50 border-stone-200 hover:bg-stone-100'
                      )}
                    >
                      <div className="w-9 h-9 rounded-lg bg-orange-100 text-orange-700 flex items-center justify-center shrink-0">
                        {tpl.icon}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="font-bold text-stone-900">{tpl.label}</div>
                        <div className="text-xs text-stone-500">{tpl.desc}</div>
                      </div>
                      <Wand2 className="w-5 h-5 text-orange-600 shrink-0" />
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* STEP 2: REVIEW */}
          {currentStep === 'review' && (
            <div className="space-y-5">
              {/* Parsed Intent Chips */}
              <div>
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-bold uppercase tracking-wider text-stone-500">
                    Parsed Intent (Gnani Prisma v3.0)
                  </span>
                  <RefreshCw className="w-4 h-4 text-orange-600 cursor-pointer hover:rotate-90 transition-transform" />
                </div>
                <div className="flex flex-wrap gap-2">
                  {parsedIntents.map((intent) => (
                    <span key={intent.id} className={`px-3 py-1.5 rounded-full text-xs font-semibold ${intent.color} flex items-center gap-1.5`}>
                      {intent.icon}
                      {intent.label}
                    </span>
                  ))}
                  {parsedIntents.length === 0 && (
                    <span className="px-3 py-1.5 rounded-full text-xs text-stone-500 bg-stone-100">
                      No intents detected — try a template
                    </span>
                  )}
                </div>
              </div>

              {/* Owner Transcript Editor */}
              <div>
                <label className="block text-xs font-semibold text-stone-500 mb-2">
                  Your Confirmation ({selectedLanguage}):
                </label>
                <textarea
                  value={customNote}
                  onChange={(e) => setCustomNote(e.target.value)}
                  rows={3}
                  className="w-full rounded-xl border border-stone-300 bg-stone-50 p-3 text-sm font-medium text-stone-900 focus:outline-none focus:border-orange-600"
                  placeholder="Edit your spoken confirmation if needed..."
                />
              </div>

              {/* Customer Reply Preview */}
              <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-200 space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-bold text-emerald-900 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-emerald-600" />
                    Customer Will Hear ({customerLanguage}):
                  </span>
                  <span className="font-mono text-[10px] text-emerald-700">Gnani Timbre (TTS)</span>
                </div>

                {/* Playable TTS Preview */}
                <div className="p-3 rounded-xl bg-white border border-emerald-200 flex items-center gap-3">
                  <button className="w-10 h-10 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white flex items-center justify-center shrink-0 shadow-xs">
                    <Volume2 className="w-4 h-4" />
                  </button>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-stone-900 truncate">{customerPreview || 'Preview will appear here'}</p>
                    <p className="text-[11px] text-stone-500 mt-0.5">Audio preview of synthesized voice note</p>
                  </div>
                </div>

                {/* Companion Text Message */}
                <div className="p-3 rounded-xl bg-white/90 border border-emerald-200/80 text-sm text-stone-900 whitespace-pre-line leading-relaxed">
                  {customerPreview || 'Text message will appear here'}
                </div>
              </div>
            </div>
          )}

          {/* STEP 3: SENDING */}
          {currentStep === 'sending' && (
            <div className="flex flex-col items-center justify-center h-64">
              <div className="w-16 h-16 rounded-full bg-emerald-100 flex items-center justify-center mb-4 animate-pulse">
                <Send className="w-8 h-8 text-emerald-600" />
              </div>
              <h3 className="text-lg font-bold text-stone-900">Sending Voice Note & Text...</h3>
              <p className="text-stone-500 mt-1 text-center">Delivering to {customerName} via WhatsApp in {customerLanguage}</p>
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="p-5 border-t border-stone-200 bg-stone-50/50 sticky bottom-0">
          {currentStep === 'record' && (
            <div className="flex justify-end gap-3">
              <button onClick={onClose} className="btn-secondary">
                Cancel
              </button>
            </div>
          )}

          {currentStep === 'review' && (
            <div className="flex justify-between">
              <button onClick={handleBackToRecord} className="btn-secondary flex items-center gap-2">
                <ArrowRight className="w-4 h-4 -rotate-180" />
                Back
              </button>
              <button
                onClick={handleConfirm}
                disabled={isProcessing}
                className="btn-primary flex items-center gap-2 px-6 py-2.5"
              >
                <Send className="w-4 h-4" />
                Send to {customerName.split(' ')[0]}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}