// Audio Waveform Player Component
import { useEffect, useRef, useCallback } from 'react';
import { cn } from '../../utils';
import { Play, Pause } from 'lucide-react';

interface AudioWaveformProps {
  waveform: number[];
  duration: string;
  isPlaying: boolean;
  onPlay: () => void;
  onPause: () => void;
  progress: number; // 0-100
  className?: string;
  showProgress?: boolean;
}

export function AudioWaveform({
  waveform,
  duration,
  isPlaying,
  onPlay,
  onPause,
  progress,
  className,
  showProgress = true,
}: AudioWaveformProps) {
  const barsRef = useRef<Array<HTMLDivElement | null>>([]);

  // Animate bars when playing
  useEffect(() => {
    if (!isPlaying) return;

    const animateBars = () => {
      barsRef.current.forEach((bar, index) => {
        if (bar) {
          const baseHeight = waveform[index] || 20;
          const variation = Math.random() * 20 + 10;
          bar.style.height = `${Math.min(100, baseHeight + variation)}%`;
        }
      });
    };

    const interval = setInterval(animateBars, 150);
    return () => clearInterval(interval);
  }, [isPlaying, waveform]);

  // Reset bars when paused
  useEffect(() => {
    if (!isPlaying) {
      barsRef.current.forEach((bar, index) => {
        if (bar) {
          const height = waveform[index] || 20;
          bar.style.height = `${height}%`;
        }
      });
    }
  }, [isPlaying, waveform]);

  const handleToggle = useCallback(() => {
    if (isPlaying) {
      onPause();
    } else {
      onPlay();
    }
  }, [isPlaying, onPlay, onPause]);

  const maxHeight = Math.max(...waveform, 20);

  return (
    <div className={cn('p-4 rounded-2xl bg-stone-50 border border-stone-200', className)}>
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <button
            onClick={handleToggle}
            className={cn(
              'w-10 h-10 rounded-full flex items-center justify-center transition-all shadow-md',
              isPlaying ? 'bg-orange-600 text-white' : 'bg-stone-900 text-white hover:bg-orange-600'
            )}
            aria-label={isPlaying ? 'Pause audio' : 'Play audio'}
          >
            {isPlaying ? <Pause className="w-5 h-5" /> : <Play className="w-5 h-5 ml-0.5" />}
          </button>
          <div>
            <p className="text-sm font-semibold text-stone-900">Customer Voice Note</p>
            <p className="text-[11px] text-stone-500">{duration}</p>
          </div>
        </div>
        {showProgress && (
          <div className="text-right">
            <p className="text-[11px] font-mono text-stone-500">
              {isPlaying ? 'Playing...' : duration}
            </p>
            <div className="w-32 h-1.5 bg-stone-200 rounded-full mt-1 overflow-hidden">
              <div
                className="h-full bg-orange-500 rounded-full transition-all duration-150"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}
      </div>

      <div className="h-12 flex items-end gap-1" role="img" aria-label="Audio waveform">
        {waveform.map((value, index) => {
          const height = Math.max(15, (value / maxHeight) * 100);
          const isPlayed = progress > (index / waveform.length) * 100;

          return (
            <div
              key={index}
              ref={(el) => { barsRef.current[index] = el; }}
              className={cn(
                'waveform-bar flex-1 rounded-full transition-all duration-150',
                isPlaying
                  ? isPlayed
                    ? 'bg-orange-500'
                    : 'bg-orange-200'
                  : 'bg-stone-300'
              )}
              style={{ height: `${height}%` }}
            />
          );
        })}
      </div>
    </div>
  );
}