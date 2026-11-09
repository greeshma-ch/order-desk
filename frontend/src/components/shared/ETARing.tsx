// ETA Ring Component (Circular Progress)
import { cn } from '../../utils';

interface ETARingProps {
  etaMinutes: number | null;
  size?: number;
  strokeWidth?: number;
  className?: string;
}

export function ETARing({ etaMinutes, size = 120, strokeWidth = 8, className }: ETARingProps) {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;

  // If no ETA, show static ring
  if (!etaMinutes || etaMinutes <= 0) {
    return (
      <div className={cn('flex items-center justify-center', className)} style={{ width: size, height: size }}>
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="#e5e7eb"
            strokeWidth={strokeWidth}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="#10b981"
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={0}
            strokeLinecap="round"
            className="text-emerald-500"
          />
        </svg>
        <div className="absolute flex flex-col items-center">
          <span className="font-display font-bold text-2xl text-stone-900">--</span>
          <span className="text-[11px] text-stone-500">min</span>
        </div>
      </div>
    );
  }

  // Calculate progress (assuming max ETA of 60 minutes for full circle)
  const maxEta = 60;
  const progress = Math.min(1, etaMinutes / maxEta);
  const offset = circumference * (1 - progress);

  // Color based on urgency
  let strokeColor = '#10b981'; // emerald-500
  if (etaMinutes <= 10) strokeColor = '#ef4444'; // rose-500
  else if (etaMinutes <= 20) strokeColor = '#f59e0b'; // amber-500

  return (
    <div className={cn('relative flex items-center justify-center', className)} style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} style={{ transform: 'rotate(-90deg)' }}>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="#e5e7eb"
          strokeWidth={strokeWidth}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth={strokeWidth}
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          strokeLinecap="round"
          style={{
            transition: 'stroke-dashoffset 1s ease-out, stroke 0.3s ease',
          }}
        />
      </svg>
      <div className="absolute flex flex-col items-center">
        <span className="font-display font-bold text-2xl text-stone-900">{etaMinutes}</span>
        <span className="text-[11px] text-stone-500">min</span>
      </div>
    </div>
  );
}