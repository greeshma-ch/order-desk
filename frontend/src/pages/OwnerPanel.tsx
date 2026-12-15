// Owner Panel Page Component
import { useState, useMemo } from 'react';
import { Sidebar } from '../components/layout/Sidebar';
import { TopBar } from '../components/layout/TopBar';
import { KanbanBoard } from '../components/owner/KanbanBoard';
import { OrderDetail } from '../components/owner/OrderDetail';
import { VoiceCommand } from '../components/owner/VoiceCommand';
import { useOrders, useOrderDetail, useOwnerAction, useSimulatorSend, useApproveOutbox } from '../api/client';
import type { OrderSummary, OrderStatus, OrderActionRequest } from '../types/api';
import { useToast } from '../components/shared/useToast';

export function OwnerPanel() {
  const [selectedOrderId, setSelectedOrderId] = useState<string | null>(null);
  const [filterStatus, setFilterStatus] = useState<OrderStatus | 'ALL'>('ALL');
  const [isVoiceCommandOpen, setIsVoiceCommandOpen] = useState(false);
  const [voiceCommandOrder, setVoiceCommandOrder] = useState<OrderSummary | null>(null);

  const { showToast } = useToast();

  // Fetch orders for Kanban board
  const { data: ordersResponse } = useOrders({
    status: filterStatus !== 'ALL' ? filterStatus : undefined,
  });

  // Fetch detail for selected order
  const { data: selectedOrderDetail } = useOrderDetail(selectedOrderId || '');

  // Mutations for real API calls
  const ownerAction = useOwnerAction();
  const simulatorSend = useSimulatorSend();
  const approveOutbox = useApproveOutbox();

  const orders = useMemo(() => ordersResponse?.items || [], [ordersResponse?.items]);
  const selectedOrderSummary = useMemo(() => {
    return orders.find(o => o.id === selectedOrderId) || null;
  }, [orders, selectedOrderId]);

  const handleSelectOrder = (orderId: string) => {
    setSelectedOrderId(orderId);
  };

  const handleOrderAction = (action: string, data?: Record<string, unknown>) => {
    const orderId = data?.orderId as string | undefined;
    if (!orderId) {
      showToast({ title: 'Error', message: 'No order ID provided', type: 'error' });
      return;
    }

    const actionRequest: OrderActionRequest = {
      action: action as OrderActionRequest['action'],
      ready_at: data?.ready_at as string | null,
      eta_minutes: data?.eta_minutes as number | null,
      rider: data?.rider as string | null,
      reason: data?.reason as string | null,
      item: data?.item as string | null,
      minutes: data?.minutes as number | null,
    };

    ownerAction.mutate(
      { id: orderId, action: actionRequest },
      {
        onSuccess: () => {
          showToast({ title: 'Success', message: `Order ${action} completed`, type: 'success' });
        },
        onError: (error: Error) => {
          showToast({ title: 'Error', message: error.message, type: 'error' });
        },
      }
    );

    // Close voice command modal for certain actions
    if (action === 'accept' || action === 'reject' || action === 'unavailable') {
      setIsVoiceCommandOpen(false);
      setVoiceCommandOrder(null);
    }
  };

  const handleSimulateOrder = () => {
    simulatorSend.mutate(
      { text: 'Test order from simulator', business_id: 1, lang_pref: 'hinglish' },
      {
        onSuccess: () => {
          showToast({ title: 'Simulated', message: 'Test order created', type: 'success' });
        },
        onError: (error: Error) => {
          showToast({ title: 'Error', message: error.message, type: 'error' });
        },
      }
    );
  };

  const handleSendConfirmation = () => {
    if (!selectedOrderId) return;
    // Find the outbox item to approve - this would need the outbox ID from the order detail
    // For now, we'll use the order detail's outbox if available
    const orderDetail = selectedOrderDetail as { outbox?: Array<{ id: string; state: string }> } | undefined;
    const outbox = orderDetail?.outbox;
    if (outbox && outbox.length > 0) {
      const draftOutbox = outbox.find((o) => o.state === 'draft');
      if (draftOutbox) {
        approveOutbox.mutate(draftOutbox.id, {
          onSuccess: () => {
            showToast({ title: 'Sent', message: 'Confirmation sent to customer', type: 'success' });
          },
          onError: (error: Error) => {
            showToast({ title: 'Error', message: error.message, type: 'error' });
          },
        });
      }
    }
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
          onSimulateClick={handleSimulateOrder}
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
              onClose={() => setSelectedOrderId(null)}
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
          // The VoiceCommand modal is used from OrderDetail's action modal
          // The actual API call happens in handleOrderAction
        }}
        customerLanguage={voiceCommandOrder?.language || 'hinglish'}
        customerName={voiceCommandOrder?.customer_name || 'Customer'}
        defaultLanguage="hinglish"
        defaultTemplateId="tpl-20m"
      />
    </div>
  );
}