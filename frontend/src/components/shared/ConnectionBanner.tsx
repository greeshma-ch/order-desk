import { useQuery } from '@tanstack/react-query';
import { cn } from '../../utils';
import { WifiOff, Info } from 'lucide-react';

export function ConnectionBanner() {
  const shouldUseMocks = import.meta.env.VITE_USE_MOCKS !== 'false';
  const apiBase = import.meta.env.VITE_API_BASE_URL || '/api';

  // Check backend health when not using mocks
  const { data: health, isError, isLoading } = useQuery({
    queryKey: ['health-banner'],
    queryFn: async () => {
      const res = await fetch(`${apiBase}/health`);
      if (!res.ok) throw new Error('Backend unhealthy');
      return res.json();
    },
    enabled: !shouldUseMocks,
    refetchInterval: 30000,
    staleTime: 10000,
    retry: 1,
  });

  // Show banner if mocks are on OR backend is unreachable
  if (!shouldUseMocks && !isError && !isLoading && health?.status === 'ok') {
    return null;
  }

  const isMockMode = shouldUseMocks;

  return (
    <div
      className={cn(
        'fixed top-0 left-0 right-0 z-50 px-4 py-2.5 text-center text-sm font-medium transition-all duration-300',
        isMockMode
          ? 'bg-amber-100 text-amber-900 border-b border-amber-300'
          : 'bg-rose-100 text-rose-900 border-b border-rose-300'
      )}
      role="alert"
      aria-live="polite"
    >
      <div className="max-w-7xl mx-auto flex items-center justify-center gap-2">
        {isMockMode ? (
          <>
            <Info className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>Mock mode enabled (VITE_USE_MOCKS=true) — using simulated data</span>
          </>
        ) : (
          <>
            <WifiOff className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>Backend unreachable at {apiBase} — showing cached/fallback data</span>
          </>
        )}
        {!isMockMode && isLoading && (
          <span className="text-[11px] opacity-70">(checking…)</span>
        )}
      </div>
    </div>
  );
}