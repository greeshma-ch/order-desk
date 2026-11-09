// Hold-to-Talk Voice Order Component
import { useState, useRef, useEffect, useCallback } from 'react';
import { cn } from '../../utils';
import { Mic, X, Loader2 } from 'lucide-react';

interface HoldToTalkProps {
  onRecordingComplete?: (audioBlob: Blob) => void;
  language?: string;
  className?: string;
}

export function HoldToTalk({ onRecordingComplete, language = 'en', className }: HoldToTalkProps) {
  const [isRecording, setIsRecording] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [recordingTime, setRecordingTime] = useState(0);
  const [waveform, setWaveform] = useState<number[]>(Array(50).fill(10));

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const recordingIntervalRef = useRef<ReturnType<typeof setInterval>>();
  // Generate mock waveform for visual feedback
  useEffect(() => {
    if (!isRecording) return;

    const generateWaveform = () => {
      setWaveform(prev => [
        ...prev.slice(1),
        Math.random() * 80 + 20,
      ]);
    };

    const interval = setInterval(generateWaveform, 100);
    return () => clearInterval(interval);
  }, [isRecording]);

  const startRecording = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });

      mediaRecorderRef.current = new MediaRecorder(stream, {
        mimeType: 'audio/webm;codecs=opus',
      });

      audioChunksRef.current = [];

      mediaRecorderRef.current.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorderRef.current.onstop = () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm;codecs=opus' });
        onRecordingComplete?.(audioBlob);

        // Stop all tracks
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorderRef.current.start(100); // Collect data every 100ms
      setIsRecording(true);
      setRecordingTime(0);

      // Timer
      recordingIntervalRef.current = setInterval(() => {
        setRecordingTime(prev => prev + 1);
      }, 1000);
    } catch (error) {
      console.error('Failed to start recording:', error);
      alert('Could not access microphone. Please check permissions.');
    }
  }, [onRecordingComplete]);

  const stopRecording = useCallback(() => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      setIsProcessing(true);
      // Simulate processing time, then reset
      setTimeout(() => setIsProcessing(false), 1500);

      if (recordingIntervalRef.current) clearInterval(recordingIntervalRef.current);
    }
  }, [isRecording]);

  const cancelRecording = useCallback(() => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      // Don't send the recording
      audioChunksRef.current = [];
      setIsRecording(false);
      // No processing state for cancellation

      if (recordingIntervalRef.current) clearInterval(recordingIntervalRef.current);
    }
  }, [isRecording]);

  const handleMouseDown = (e: React.MouseEvent) => {
    e.preventDefault();
    startRecording();
  };

  const handleMouseUp = (e: React.MouseEvent) => {
    e.preventDefault();
    stopRecording();
  };

  const handleMouseLeave = () => {
    // Only stop if we're actually recording
    if (isRecording) {
      stopRecording();
    }
  };

  const handleTouchStart = (e: React.TouchEvent) => {
    e.preventDefault();
    startRecording();
  };

  const handleTouchEnd = (e: React.TouchEvent) => {
    e.preventDefault();
    stopRecording();
  };

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <div className={cn('p-4 rounded-2xl bg-stone-50 border border-stone-200', className)}>
      <div className="text-center mb-4">
        <p className="text-sm font-medium text-stone-900 mb-1">Hold to Record Voice Order</p>
        <p className="text-[11px] text-stone-500">
          Speak in {language === 'hi' ? 'Hindi' : language === 'bn' ? 'Bengali' : language === 'hinglish' ? 'Hinglish' : language === 'benglish' ? 'Benglish' : 'English'}
        </p>
      </div>

      {!isRecording && !isProcessing ? (
        // Initial state - Hold button
        <div className="flex flex-col items-center gap-4">
          <button
            onMouseDown={handleMouseDown}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseLeave}
            onTouchStart={handleTouchStart}
            onTouchEnd={handleTouchEnd}
            className="relative w-24 h-24 rounded-full bg-gradient-to-br from-orange-600 to-orange-700 text-white flex items-center justify-center shadow-lg shadow-orange-900/30 active:scale-95 transition-transform"
            aria-label="Hold to record voice order"
          >
            <Mic className="w-8 h-8" />
            <span className="absolute bottom-2 left-1/2 -translate-x-1/2 text-[10px] font-semibold opacity-90">
              Hold
            </span>
          </button>
          <p className="text-[11px] text-stone-500">Press and hold the button to record</p>
        </div>
      ) : isRecording ? (
        // Recording state
        <div className="flex flex-col items-center gap-4">
          <div className="relative">
            <button
              onMouseUp={handleMouseUp}
              onMouseLeave={handleMouseLeave}
              onTouchEnd={handleTouchEnd}
              className="relative w-24 h-24 rounded-full bg-rose-600 text-white flex items-center justify-center shadow-lg animate-pulse"
              aria-label="Release to stop recording"
            >
              <Mic className="w-8 h-8" />
              <span className="absolute -top-3 left-1/2 -translate-x-1/2 w-6 h-6 rounded-full bg-rose-600 animate-ping opacity-75" />
            </button>

            {/* Waveform visualization */}
            <div className="absolute bottom-16 left-1/2 -translate-x-1/2 w-40 h-16 flex items-end justify-center gap-1 pointer-events-none">
              {waveform.map((value, index) => (
                <div
                  key={index}
                  className="waveform-bar bg-rose-500 rounded-t"
                  style={{
                    height: `${value}%`,
                    animationDelay: `${index * 20}ms`,
                  }}
                />
              ))}
            </div>
          </div>

          <div className="flex items-center gap-4 text-sm">
            <span className="font-mono text-rose-600 font-bold">{formatTime(recordingTime)}</span>
            <button
              onClick={cancelRecording}
              className="text-stone-500 hover:text-rose-600 flex items-center gap-1"
            >
              <X className="w-4 h-4" />
              <span>Cancel</span>
            </button>
          </div>

          <p className="text-[11px] text-stone-500">Release to send</p>
        </div>
      ) : (
        // Processing state
        <div className="flex flex-col items-center gap-4">
          <div className="w-24 h-24 rounded-full bg-stone-200 flex items-center justify-center">
            <Loader2 className="w-8 h-8 text-stone-500 animate-spin" />
          </div>
          <p className="text-sm font-medium text-stone-700">Processing your voice order...</p>
          <p className="text-[11px] text-stone-500">This may take a few seconds</p>
        </div>
      )}
    </div>
  );
}