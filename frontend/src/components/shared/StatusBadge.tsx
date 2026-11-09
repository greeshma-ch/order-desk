// Status Badge Component
import { cn } from '../../utils';
import { Clock, AlertCircle, CheckCircle2, Truck, XCircle, UserCheck } from 'lucide-react';
import type { OrderStatus } from '../../types/api';

interface StatusBadgeProps {
  status: OrderStatus;
  size?: 'sm' | 'md';
  showIcon?: boolean;
  className?: string;
}

const statusConfig: Record<OrderStatus, { label: string; badgeClass: string; icon: React.ReactNode }> = {
  AWAITING_OWNER: {
    label: 'Awaiting Owner',
    badgeClass: 'bg-orange-50 text-orange-700 border-orange-200',
    icon: <Clock className="w-3 h-3 text-orange-600" />,
  },
  CONFIRMED: {
    label: 'Confirmed',
    badgeClass: 'bg-amber-50 text-amber-700 border-amber-200',
    icon: <CheckCircle2 className="w-3 h-3 text-amber-600" />,
  },
  PREPARING: {
    label: 'Preparing',
    badgeClass: 'bg-amber-50 text-amber-700 border-amber-200',
    icon: <Clock className="w-3 h-3 text-amber-600 animate-pulse" />,
  },
  ALMOST_READY: {
    label: 'Almost Ready',
    badgeClass: 'bg-amber-50 text-amber-700 border-amber-200',
    icon: <AlertCircle className="w-3 h-3 text-amber-600" />,
  },
  READY: {
    label: 'Ready',
    badgeClass: 'bg-sky-50 text-sky-700 border-sky-200',
    icon: <CheckCircle2 className="w-3 h-3 text-sky-600" />,
  },
  OUT_FOR_DELIVERY: {
    label: 'Out for Delivery',
    badgeClass: 'bg-violet-50 text-violet-700 border-violet-200',
    icon: <Truck className="w-3 h-3 text-violet-600" />,
  },
  COMPLETED: {
    label: 'Completed',
    badgeClass: 'bg-stone-50 text-stone-700 border-stone-200',
    icon: <CheckCircle2 className="w-3 h-3 text-stone-600" />,
  },
  CANCELLED: {
    label: 'Cancelled',
    badgeClass: 'bg-rose-50 text-rose-700 border-rose-200',
    icon: <XCircle className="w-3 h-3 text-rose-600" />,
  },
  REJECTED: {
    label: 'Rejected',
    badgeClass: 'bg-rose-50 text-rose-700 border-rose-200',
    icon: <XCircle className="w-3 h-3 text-rose-600" />,
  },
  CUSTOMER_CHOICE: {
    label: 'Customer Choice',
    badgeClass: 'bg-rose-100 text-rose-800 border-rose-300',
    icon: <UserCheck className="w-3 h-3 text-rose-600" />,
  },
  NEEDS_HUMAN: {
    label: 'Needs Human',
    badgeClass: 'bg-rose-100 text-rose-800 border-rose-300',
    icon: <AlertCircle className="w-3 h-3 text-rose-600" />,
  },
};

export function StatusBadge({ status, size = 'md', showIcon = true, className }: StatusBadgeProps) {
  const config = statusConfig[status] || statusConfig.AWAITING_OWNER;
  const textSize = size === 'sm' ? 'text-[10px]' : 'text-[11px]';
  const iconSize = size === 'sm' ? 'w-3 h-3' : 'w-3.5 h-3.5';
  const padding = size === 'sm' ? 'px-1.5 py-0.5' : 'px-2 py-0.5';

  return (
    <span className={cn('inline-flex items-center gap-1.5 font-semibold rounded-md border', config.badgeClass, textSize, padding, className)}>
      {showIcon && <span className={cn(iconSize)}>{config.icon}</span>}
      {config.label}
    </span>
  );
}