// Top Bar Component
import { cn } from '../../utils';
import { Globe, Plus } from 'lucide-react';
import type { LanguageCode } from '../../types/api';

interface TopBarProps {
  title: string;
  subtitle?: string;
  onSimulateClick?: () => void;
  showLanguageChips?: boolean;
  activeLanguage?: LanguageCode;
  onLanguageChange?: (lang: LanguageCode) => void;
  className?: string;
}

const LANGUAGES: { code: LanguageCode; label: string }[] = [
  { code: 'hinglish', label: 'Hinglish' },
  { code: 'benglish', label: 'Benglish' },
  { code: 'hi', label: 'Hindi' },
  { code: 'bn', label: 'Bengali' },
  { code: 'en', label: 'English' },
];

export function TopBar({
  title,
  subtitle,
  onSimulateClick,
  showLanguageChips = true,
  activeLanguage,
  onLanguageChange,
  className,
}: TopBarProps) {
  return (
    <header className={cn('bg-white/80 backdrop-blur-md border-b border-stone-200 px-6 py-3.5 flex flex-wrap items-center justify-between gap-4 sticky top-0 z-20', className)}>
      <div>
        <h1 className="text-lg font-bold text-stone-900">{title}</h1>
        {subtitle && <p className="text-xs text-stone-500">{subtitle}</p>}
      </div>

      <div className="flex items-center gap-3">
        {showLanguageChips && (
          <div className="hidden xl:flex items-center gap-1.5 bg-stone-100 px-3 py-1.5 rounded-lg border border-stone-200">
            <Globe className="w-3.5 h-3.5 text-stone-500 mr-1" />
            {LANGUAGES.map((lang) => (
              <button
                key={lang.code}
                onClick={() => onLanguageChange?.(lang.code)}
                className={cn(
                  'text-[11px] font-semibold px-2 py-0.5 rounded transition-all',
                  activeLanguage === lang.code
                    ? 'bg-white text-stone-900 shadow-sm'
                    : 'text-stone-600 hover:text-stone-900 hover:bg-white'
                )}
              >
                {lang.label}
              </button>
            ))}
          </div>
        )}

        {onSimulateClick && (
          <button
            onClick={onSimulateClick}
            className="px-3.5 py-2 rounded-xl bg-stone-900 hover:bg-stone-700 text-white text-xs font-semibold flex items-center gap-2 shadow-xs transition-all"
          >
            <Plus className="w-4 h-4 text-orange-400" />
            <span>Test Live Customer Voice Note</span>
          </button>
        )}
      </div>
    </header>
  );
}