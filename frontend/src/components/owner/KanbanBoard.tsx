// Kanban Board Component
import { cn } from '../../utils';
import { useOrders } from '../../api/client';
import { OrderCard } from './OrderCard';
import type { OrderStatus, OrderSummary, KanbanColumnId } from '../../types/api';
import { KANBAN_COLUMNS } from '../../types/api';

interface KanbanBoardProps {
  selectedOrderId?: string;
  onSelectOrder: (orderId: string) => void;
  filterStatus?: OrderStatus | 'ALL';
  onFilterStatusChange?: (status: OrderStatus | 'ALL') => void;
  className?: string;
}

export function KanbanBoard({ selectedOrderId, onSelectOrder, filterStatus = 'ALL', onFilterStatusChange, className }: KanbanBoardProps) {
  const { data: ordersResponse, isLoading, error } = useOrders({
    status: filterStatus !== 'ALL' ? filterStatus : undefined,
  });

  const orders = ordersResponse?.items || [];

  // Group orders by kanban column
  const columns = KANBAN_COLUMNS.map(column => ({
    ...column,
    orders: orders.filter(order => column.statuses.includes(order.status)),
  }));

  if (isLoading) {
    return (
      <div className={cn('flex-1 overflow-x-auto', className)}>
        <div className="flex gap-3 min-w-max p-3">
          {KANBAN_COLUMNS.map(col => (
            <div key={col.id} className="bg-white rounded-2xl border border-stone-200 p-4 min-w-[280px] min-h-[400px] flex-shrink-0">
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-semibold text-stone-900">{col.title}</h3>
                <div className="w-8 h-8 rounded-full bg-stone-200 animate-pulse" />
              </div>
              <div className="space-y-3">
                {[1, 2, 3].map(i => (
                  <div key={i} className="h-24 bg-stone-100 rounded-xl animate-pulse" />
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className={cn('flex-1 overflow-x-auto', className)}>
        <div className="bg-rose-50 border border-rose-200 rounded-xl p-6 text-center">
          <p className="text-rose-700">Failed to load orders</p>
          <button className="btn-secondary mt-2" onClick={() => window.location.reload()}>
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className={cn('flex-1 overflow-x-auto border-r border-stone-200 bg-stone-50 flex flex-col', className)}>
      {/* Filter Bar */}
      <div className="p-4 border-b border-stone-200 flex-shrink-0">
        <div className="flex items-center gap-1 bg-stone-100 p-1 rounded-xl w-full">
          {[
            { id: 'ALL', label: `All (${orders.length})` },
            { id: 'AWAITING_OWNER', label: `Needs Voice (${orders.filter(o => o.status === 'AWAITING_OWNER').length})` },
            { id: 'CONFIRMED', label: `Confirmed (${orders.filter(o => o.status === 'CONFIRMED').length})` },
            { id: 'PREPARING', label: `Preparing (${orders.filter(o => ['PREPARING', 'ALMOST_READY'].includes(o.status)).length})` },
            { id: 'READY', label: `Ready (${orders.filter(o => o.status === 'READY').length})` },
            { id: 'OUT_FOR_DELIVERY', label: `Out (${orders.filter(o => o.status === 'OUT_FOR_DELIVERY').length})` },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => onFilterStatusChange?.(tab.id as OrderStatus | 'ALL')}
              className={cn(
                'flex-1 py-1.5 px-2 rounded-lg text-xs font-semibold transition-all whitespace-nowrap',
                filterStatus === tab.id
                  ? 'bg-white text-stone-900 shadow-xs'
                  : 'text-stone-500 hover:text-stone-900'
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Kanban Columns - Horizontal Scroll */}
      <div className="flex-1 flex gap-3 p-3 min-h-0 min-w-max">
        {columns.map((column) => (
          <KanbanColumn
            key={column.id}
            column={column}
            selectedOrderId={selectedOrderId}
            onSelectOrder={onSelectOrder}
          />
        ))}
      </div>
    </div>
  );
}

interface KanbanColumnProps {
  column: {
    id: KanbanColumnId;
    title: string;
    statuses: OrderStatus[];
    orders: OrderSummary[];
  };
  selectedOrderId?: string;
  onSelectOrder: (orderId: string) => void;
}

function KanbanColumn({ column, selectedOrderId, onSelectOrder }: KanbanColumnProps) {
  const flaggedCount = column.orders.filter(o => o.status === 'CUSTOMER_CHOICE' || o.status === 'NEEDS_HUMAN').length;

  return (
    <div className="bg-white rounded-2xl border border-stone-200 flex flex-col min-h-0">
      <div className="p-3 border-b border-stone-200 flex items-center justify-between">
        <h3 className="font-semibold text-stone-900 flex items-center gap-2">
          {column.title}
          <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-stone-100 text-stone-600">
            {column.orders.length}
          </span>
          {flaggedCount > 0 && (
            <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-rose-100 text-rose-700">
              {flaggedCount} flagged
            </span>
          )}
        </h3>
      </div>

      <div className="flex-1 overflow-y-auto divide-y divide-stone-100 p-2 space-y-2">
        {column.orders.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-32 text-stone-400">
            <p className="text-xs">No orders</p>
          </div>
        ) : (
          column.orders.map((order) => (
            <OrderCard
              key={order.id}
              order={order}
              isSelected={order.id === selectedOrderId}
              onClick={() => onSelectOrder(order.id)}
            />
          ))
        )}
      </div>
    </div>
  );
}