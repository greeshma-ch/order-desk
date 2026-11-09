// Status Timeline Component
import { cn } from '../../utils';
import { CheckCircle2, Clock, Truck, XCircle, AlertCircle, UserCheck, Package } from 'lucide-react';
import type { OrderStatus } from '../../types/api';

interface TimelineStep {
  status: OrderStatus;
  label: string;
  time?: string;
  isCurrent: boolean;
  isCompleted: boolean;
  description?: string;
  icon: React.ReactNode;
}

const stepIcons: Record<OrderStatus, React.ReactNode> = {
  AWAITING_OWNER: <Clock className="w-4 h-4" />,
  CONFIRMED: <CheckCircle2 className="w-4 h-4" />,
  PREPARING: <Package className="w-4 h-4" />,
  ALMOST_READY: <AlertCircle className="w-4 h-4" />,
  READY: <CheckCircle2 className="w-4 h-4" />,
  OUT_FOR_DELIVERY: <Truck className="w-4 h-4" />,
  COMPLETED: <CheckCircle2 className="w-4 h-4" />,
  CANCELLED: <XCircle className="w-4 h-4" />,
  REJECTED: <XCircle className="w-4 h-4" />,
  CUSTOMER_CHOICE: <UserCheck className="w-4 h-4" />,
  NEEDS_HUMAN: <AlertCircle className="w-4 h-4" />,
};

const stepLabels: Record<OrderStatus, string> = {
  AWAITING_OWNER: 'Order Received',
  CONFIRMED: 'Confirmed',
  PREPARING: 'Preparing',
  ALMOST_READY: 'Almost Ready',
  READY: 'Ready for Pickup',
  OUT_FOR_DELIVERY: 'Out for Delivery',
  COMPLETED: 'Delivered',
  CANCELLED: 'Cancelled',
  REJECTED: 'Rejected',
  CUSTOMER_CHOICE: 'Awaiting Choice',
  NEEDS_HUMAN: 'Needs Attention',
};

interface TimelineProps {
  currentStatus: OrderStatus;
  steps?: OrderStatus[];
  className?: string;
}

const DEFAULT_STEPS: OrderStatus[] = [
  'AWAITING_OWNER',
  'CONFIRMED',
  'PREPARING',
  'READY',
  'OUT_FOR_DELIVERY',
  'COMPLETED',
];

export function Timeline({ currentStatus, steps = DEFAULT_STEPS, className }: TimelineProps) {
  const currentIndex = steps.indexOf(currentStatus);
  const isFinal = ['COMPLETED', 'CANCELLED', 'REJECTED'].includes(currentStatus);

  const timelineSteps: TimelineStep[] = steps.map((status, index) => ({
    status,
    label: stepLabels[status] || status,
    isCurrent: index === currentIndex && !isFinal,
    isCompleted: index < currentIndex || (index === currentIndex && isFinal),
    icon: stepIcons[status],
  }));

  return (
    <div className={cn('space-y-4', className)}>
      {timelineSteps.map((step, index) => (
        <div key={step.status} className="flex gap-3">
          {/* Connector line */}
          <div className="flex flex-col items-center">
            <div
              className={cn(
                'w-8 h-8 rounded-full flex items-center justify-center border-2 transition-colors',
                step.isCompleted
                  ? 'bg-emerald-500 border-emerald-500 text-white'
                  : step.isCurrent
                  ? 'bg-orange-500 border-orange-500 text-white'
                  : 'bg-stone-100 border-stone-300 text-stone-400'
              )}
            >
              {step.icon}
            </div>
            {index < timelineSteps.length - 1 && (
              <div
                className={cn(
                  'w-0.5 flex-1 mt-1',
                  step.isCompleted ? 'bg-emerald-500' : 'bg-stone-200'
                )}
              />
            )}
          </div>

          {/* Step content */}
          <div className="flex-1 min-w-0 pt-1">
            <div className="flex items-center justify-between gap-2">
              <h4 className={cn(
                'font-semibold text-sm',
                step.isCurrent ? 'text-orange-700' : step.isCompleted ? 'text-stone-900' : 'text-stone-500'
              )}>
                {step.label}
              </h4>
              {step.isCurrent && (
                <span className="px-2 py-0.5 text-[10px] font-semibold bg-orange-100 text-orange-700 rounded-full">
                  Current
                </span>
              )}
            </div>
            {step.description && (
              <p className="text-[11px] text-stone-500 mt-0.5">{step.description}</p>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}