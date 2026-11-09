// Language Badge Component
import { cn } from '../../utils';
import type { LanguageCode } from '../../types/api';

interface LanguageBadgeProps {
  language: LanguageCode;
  size?: 'sm' | 'md';
  showDot?: boolean;
  className?: string;
}

export function LanguageBadge({ language, size = 'md', showDot = true, className }: LanguageBadgeProps) {
  const labels: Record<LanguageCode, { label: string; badgeClass: string; dotClass: string }> = {
    en: { label: 'EN', badgeClass: 'bg-sky-100 text-sky-900 border-sky-300', dotClass: 'bg-sky-600' },
    hi: { label: 'हिं', badgeClass: 'bg-rose-100 text-rose-900 border-rose-300', dotClass: 'bg-rose-500' },
    bn: { label: 'বাং', badgeClass: 'bg-emerald-100 text-emerald-900 border-emerald-300', dotClass: 'bg-emerald-600' },
    hinglish: { label: 'Hinglish', badgeClass: 'bg-amber-100 text-amber-900 border-amber-300', dotClass: 'bg-amber-500' },
    benglish: { label: 'Benglish', badgeClass: 'bg-orange-100 text-orange-900 border-orange-300', dotClass: 'bg-orange-600' },
  };

  const config = labels[language] || labels.en;
  const textSize = size === 'sm' ? 'text-[10px]' : 'text-[11px]';
  const dotSize = size === 'sm' ? 'w-1.5 h-1.5' : 'w-2 h-2';
  const padding = size === 'sm' ? 'px-1.5 py-0.5' : 'px-2 py-0.5';

  return (
    <span className={cn('inline-flex items-center gap-1.5 font-semibold rounded-full border', config.badgeClass, textSize, padding, className)}>
      {showDot && <span className={cn('rounded-full', config.dotClass, dotSize)} />}
      {config.label}
    </span>
  );
}