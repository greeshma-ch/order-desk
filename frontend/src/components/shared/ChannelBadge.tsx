// Channel Badge Component
import { cn } from '../../utils';
import { Mic, PhoneCall, MessageSquare, Sparkles, Monitor } from 'lucide-react';
import type { OrderChannel } from '../../types/api';

interface ChannelBadgeProps {
  channel: OrderChannel;
  duration?: string;
  className?: string;
}

export function ChannelBadge({ channel, duration, className }: ChannelBadgeProps) {
  const configs: Record<OrderChannel, { label: string; icon: React.ReactNode; badgeClass: string }> = {
    WHATSAPP_VOICE: {
      label: duration ? `WA Voice (${duration})` : 'WhatsApp Voice',
      icon: <Mic className="w-3 h-3 text-emerald-600" />,
      badgeClass: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    },
    WHATSAPP_TEXT: {
      label: 'WhatsApp Text',
      icon: <MessageSquare className="w-3 h-3 text-teal-600" />,
      badgeClass: 'bg-teal-50 text-teal-800 border-teal-200',
    },
    PHONE_CALL: {
      label: duration ? `Call (${duration})` : 'Phone Call',
      icon: <PhoneCall className="w-3 h-3 text-blue-600" />,
      badgeClass: 'bg-blue-50 text-blue-800 border-blue-200',
    },
    SIMULATOR: {
      label: 'Simulator',
      icon: <Sparkles className="w-3 h-3 text-amber-600" />,
      badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
    },
    DASHBOARD: {
      label: 'Dashboard',
      icon: <Monitor className="w-3 h-3 text-violet-600" />,
      badgeClass: 'bg-violet-50 text-violet-800 border-violet-200',
    },
  };

  const config = configs[channel] || configs.WHATSAPP_VOICE;

  return (
    <span className={cn('inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-semibold border', config.badgeClass, className)}>
      {config.icon}
      {config.label}
    </span>
  );
}