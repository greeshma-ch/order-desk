// Owner Panel Page Component
import { useState, useMemo } from 'react';
import { Sidebar } from '../components/layout/Sidebar';
import { TopBar } from '../components/layout/TopBar';
import { KanbanBoard } from '../components/owner/KanbanBoard';
import { OrderDetail } from '../components/owner/OrderDetail';
import { VoiceCommand } from '../components/owner/VoiceCommand';
import { useOrders, useOrderDetail } from '../api/client';
import type { OrderSummary, OrderStatus } from '../types/api';

export function OwnerPanel() {
  const [selectedOrderId, setSelectedOrderId] = useState<string | null>(null);
  const [filterStatus, setFilterStatus] = useState<OrderStatus | 'ALL'>('ALL');
  const [isVoiceCommandOpen, setIsVoiceCommandOpen] = useState(false);
  const [voiceCommandOrder, setVoiceCommandOrder] = useState<OrderSummary | null>(null);

  // Fetch orders for Kanban board
  const { data: ordersResponse } = useOrders({
    status: filterStatus !== 'ALL' ? filterStatus : undefined,
  });

  // Fetch detail for selected order
  const { data: selectedOrderDetail } = useOrderDetail(selectedOrderId || '');

  const orders = useMemo(() => ordersResponse?.items || [], [ordersResponse?.items]);
  const selectedOrderSummary = useMemo(() => {
    return orders.find(o => o.id === selectedOrderId) || null;
  }, [orders, selectedOrderId]);

  const handleSelectOrder = (orderId: string) => {
    setSelectedOrderId(orderId);
  };

  const handleOrderAction = (action: string, data?: Record<string, unknown>) => {
    console.log('Order action:', action, data);
    // In production: call API to update order status
    // For now, just close voice command if it was opened for this action
    if (action === 'accept' || action === 'reject' || action === 'unavailable') {
      setIsVoiceCommandOpen(false);
      setVoiceCommandOrder(null);
    }
  };

  const handleSendConfirmation = () => {
    console.log('Send confirmation for order:', selectedOrderId);
    // In production: call API to send confirmation
    setIsVoiceCommandOpen(false);
    setVoiceCommandOrder(null);
  };

  // Pass either the detailed order or summary to OrderDetail
  const orderForDetail = selectedOrderDetail || selectedOrderSummary;

  return (
    <div className="min-h-screen bg-stone-50 flex">
      {/* Sidebar */}
      <Sidebar pendingCount={orders.filter(order => order.status === 'AWAITING_OWNER').length} />

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 lg:ml-64">
        {/* Top Bar */}
        <TopBar
          title="Order Desk"
          subtitle="Kitchen Console • Tablet Optimized"
          onSimulateClick={() => console.log('Simulate clicked')}
          showLanguageChips={true}
          activeLanguage="hinglish"
          onLanguageChange={(lang) => console.log('Language changed:', lang)}
        />

        {/* Kanban Board + Order Detail */}
        <div className="flex-1 flex overflow-hidden">
          {/* Kanban Board (Left) */}
          <div className="xl:w-1/2 lg:w-3/5 flex-shrink-0 border-r border-stone-200 bg-stone-50">
            <KanbanBoard
              selectedOrderId={selectedOrderId || undefined}
              onSelectOrder={handleSelectOrder}
              filterStatus={filterStatus}
              onFilterStatusChange={setFilterStatus}
            />
          </div>

          {/* Order Detail (Right) */}
          <div className="flex-1 min-w-0 overflow-hidden">
            <OrderDetail
              order={orderForDetail}
              onAction={handleOrderAction}
              onSendConfirmation={handleSendConfirmation}
            />
          </div>
        </div>
      </div>

      {/* Voice Command Modal */}
      <VoiceCommand
        isOpen={isVoiceCommandOpen}
        onClose={() => {
          setIsVoiceCommandOpen(false);
          setVoiceCommandOrder(null);
        }}
        onConfirm={(data) => {
          console.log('Voice command confirmed:', data);
          // In production: send to backend
        }}
        customerLanguage={voiceCommandOrder?.language || 'hinglish'}
        customerName={voiceCommandOrder?.customer_name || 'Customer'}
        defaultLanguage="hinglish"
        defaultTemplateId="tpl-20m"
      />
    </div>
  );
}