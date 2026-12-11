// Order Card Component (for Kanban Board)
import { cn } from '../../utils';
import { StatusBadge, LanguageBadge, ChannelBadge } from '../shared';
import { formatINR, maskPhone } from '../../utils';
import type { OrderSummary, OrderItem } from '../../types/api';

interface OrderCardProps {
  order: OrderSummary;
  isSelected: boolean;
  onClick: () => void;
}

export function OrderCard({ order, isSelected, onClick }: OrderCardProps) {
  const items: OrderItem[] = order.items ?? [];
  const totalAmount = order.total_amount || items.reduce((sum, item) => sum + (item.quantity ?? 0) * (item.unit_price ?? 0), 0);

  const isFlagged = order.status === 'CUSTOMER_CHOICE' || order.status === 'NEEDS_HUMAN';

  return (
    <div
      onClick={onClick}
      className={cn(
        'p-3 transition-all cursor-pointer relative',
        isSelected
          ? 'bg-white shadow-sm border-l-4 border-l-orange-600'
          : 'hover:bg-stone-50'
      )}
    >
      <div className="flex items-start justify-between gap-2 mb-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs font-bold text-orange-600">{order.id}</span>
          <LanguageBadge language={order.language} size="sm" />
        </div>
        <span className="text-[11px] text-stone-500 flex items-center gap-1">
          {order.requested_at && (
            <>
              <span className="font-mono">{new Date(order.requested_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true })}</span>
            </>
          )}
        </span>
      </div>

      {/* Customer & Channel Row */}
      <div className="flex items-center justify-between mb-2">
        <div className="min-w-0">
          <h4 className="font-bold text-sm text-stone-900 truncate">{order.customer_name || 'Unknown Customer'}</h4>
          <p className="text-[11px] text-stone-500 truncate">{maskPhone(order.customer_phone || '')}</p>
        </div>
        <ChannelBadge channel={order.channel} />
      </div>

      {/* Items Preview */}
      <div className="text-xs text-stone-600 mb-2 line-clamp-1">
        {items.length > 0 ? (
          items.map((item, i) => (
            <span key={item.id} className={i > 0 ? 'ml-1' : ''}>
              {(item.quantity ?? 0)}x {item.name?.split(' (')[0] || 'Unknown'}{i < items.length - 1 ? ', ' : ''}
            </span>
          ))
        ) : (
          <span className="text-stone-400 italic">No items</span>
        )}
      </div>

      {/* Footer Status & Bill */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <StatusBadge status={order.status} size="sm" />
          {isFlagged && (
            <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-rose-100 text-rose-700 animate-pulse">
              Flagged
            </span>
          )}
        </div>
        <div className="text-sm font-bold text-stone-900">
          {formatINR(totalAmount)}
          <span className="text-[11px] font-normal text-stone-500">
            ({items.reduce((s, i) => s + (i.quantity ?? 0), 0)} items)
          </span>
        </div>
      </div>
    </div>
  );
}