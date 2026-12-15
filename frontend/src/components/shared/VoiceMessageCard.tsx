// Voice Message Card Component
import { useState, useRef, useEffect } from 'react';
import { cn } from '../../utils';
import { Play, Pause, Volume2 } from 'lucide-react';
import type { LanguageCode } from '../../types/api';

interface VoiceMessageCardProps {
  audioUrl: string;
  caption: string;
  language: LanguageCode;
  timestamp: string;
  className?: string;
}

export function VoiceMessageCard({ audioUrl, caption, language, timestamp, className }: VoiceMessageCardProps) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [duration, setDuration] = useState(0);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const progressIntervalRef = useRef<ReturnType<typeof setInterval>>();

  // Construct full audio URL: backend origin (VITE_API_BASE_URL without /api) + relative path
  const apiBase = import.meta.env.VITE_API_BASE_URL || '/api';
  const backendOrigin = apiBase.replace(/\/api$/, '');
  const fullAudioUrl = `${backendOrigin}${audioUrl}`;

  useEffect(() => {
    audioRef.current = new Audio(fullAudioUrl);
    audioRef.current.addEventListener('loadedmetadata', () => {
      setDuration(audioRef.current?.duration || 0);
    });
    audioRef.current.addEventListener('ended', () => {
      setIsPlaying(false);
      setProgress(0);
      if (progressIntervalRef.current) clearInterval(progressIntervalRef.current);
    });
    return () => {
      audioRef.current?.pause();
      if (progressIntervalRef.current) clearInterval(progressIntervalRef.current);
    };
  }, [fullAudioUrl]);

  const togglePlay = () => {
    if (!audioRef.current) return;

    if (isPlaying) {
      audioRef.current.pause();
      setIsPlaying(false);
      if (progressIntervalRef.current) clearInterval(progressIntervalRef.current);
    } else {
      audioRef.current.play();
      setIsPlaying(true);
      progressIntervalRef.current = setInterval(() => {
        if (audioRef.current) {
          setProgress((audioRef.current.currentTime / audioRef.current.duration) * 100);
        }
      }, 100);
    }
  };

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  const languageLabels: Record<LanguageCode, string> = {
    en: 'English',
    hi: 'हिन्दी',
    bn: 'বাংলা',
    hinglish: 'Hinglish',
    benglish: 'Benglish',
  };

  return (
    <div className={cn('card p-4', className)}>
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <span className="w-8 h-8 rounded-full bg-emerald-100 flex items-center justify-center">
            <Volume2 className="w-4 h-4 text-emerald-600" />
          </span>
          <div>
            <p className="font-medium text-stone-900">Voice Update</p>
            <p className="text-[11px] text-stone-500">
              {languageLabels[language] || language} • {new Date(timestamp).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true })}
            </p>
          </div>
        </div>
      </div>

      {/* Audio Player */}
      <div className="p-3 rounded-xl bg-stone-50 border border-stone-200 space-y-2">
        <div className="flex items-center gap-3">
          <button
            onClick={togglePlay}
            className="w-10 h-10 rounded-full bg-emerald-600 text-white flex items-center justify-center shrink-0 shadow-xs hover:bg-emerald-700 transition-colors"
            aria-label={isPlaying ? 'Pause' : 'Play'}
          >
            {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4 ml-0.5" />}
          </button>

          <div className="flex-1 min-w-0">
            <div className="flex items-center justify-between text-[11px]">
              <span className="font-medium text-stone-700">Voice Message</span>
              <span className="font-mono text-stone-500">
                {formatTime(audioRef.current?.currentTime || 0)} / {formatTime(duration)}
              </span>
            </div>
            <div className="h-2 bg-stone-200 rounded-full overflow-hidden mt-1">
              <div
                className="h-full bg-emerald-500 rounded-full transition-all duration-100"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        </div>

        {/* Caption */}
        <div className="pt-2 border-t border-stone-200">
          <p className="text-sm text-stone-900 leading-relaxed whitespace-pre-wrap">{caption}</p>
        </div>
      </div>
    </div>
  );
}