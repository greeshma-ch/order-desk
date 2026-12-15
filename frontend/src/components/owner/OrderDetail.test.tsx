import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { OrderDetail } from './OrderDetail';
import type { OrderDetail as OrderDetailType } from '../../types/api';
import type { OrderItem } from '../../types/api'; // used in type annotation for baseItems

// Helper to create a base order detail
const createOrderDetail = (overrides: Partial<OrderDetailType> = {}): OrderDetailType => {
  const baseItems: OrderItem[] = [
    { id: 'item-1', menu_item_id: 'menu-001', name: 'Test Item', quantity: 2, unit_price: 100 },
    { id: 'item-2', menu_item_id: 'menu-002', name: 'Another Item', quantity: 1, unit_price: 150 },
  ];

  return {
    id: 'ORD-1234',
    business_id: 'biz-001',
    customer_id: 'cust-001',
    channel: 'WHATSAPP_VOICE',
    status: 'AWAITING_OWNER',
    items: baseItems,
    mode: 'delivery',
    address_text: 'Test Address',
    requested_at: '2026-11-08T10:30:00Z',
    eta_ready_at: '2026-11-08T10:50:00Z',
    delivery_eta_minutes: 20,
    rider_name: undefined,
    language: 'hinglish',
    created_at: '2026-11-08T10:30:00Z',
    updated_at: '2026-11-08T10:30:00Z',
    customer_name: 'Test Customer',
    customer_phone: '+91 9876543210',
    customer: {
      id: 'cust-001',
      business_id: 'biz-001',
      display_name: 'Test Customer',
      language_preference: 'hinglish',
      last_inbound_at: '2026-11-08T10:30:00Z',
      phone_masked: '+91 98XXX XX210',
    },
    events: [],
    outbox: [],
    ...overrides,
  };
};

describe('OrderDetail component', () => {
  it('renders with items array', () => {
    const order = createOrderDetail();
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.getByText('Test Item')).toBeInTheDocument();
    expect(screen.getByText('Another Item')).toBeInTheDocument();
    // Total: 2*100 + 1*150 = 350 + 25 delivery = 375
    // The grand total is in the table footer with text-orange-600
    expect(screen.getByText('₹375')).toBeInTheDocument();
  });

  it('renders with empty items array', () => {
    const order = createOrderDetail({ items: [] });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    // Empty items still renders the table structure, grand total should be just delivery fee
    // There are two ₹25 elements: one in delivery fee row, one in grand total
    expect(screen.getAllByText('₹25').length).toBeGreaterThanOrEqual(1);
  });

  it('renders with null items (undefined)', () => {
    const order = createOrderDetail({ items: undefined as unknown as OrderDetailType['items'] });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    // Null items defaults to empty array, renders empty table
    expect(screen.getAllByText('₹25').length).toBeGreaterThanOrEqual(1);
  });

  it('handles item with null quantity', () => {
    const order = createOrderDetail({
      items: [{ id: 'item-1', menu_item_id: 'menu-001', name: 'Test Item', quantity: null as unknown as number, unit_price: 100 }],
    });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    // Quantity is rendered in a separate cell
    expect(screen.getByText('Test Item')).toBeInTheDocument();
    expect(screen.getByText('0')).toBeInTheDocument(); // Quantity cell shows 0
    // The grand total is in the table footer - 0*100 + 25 delivery = 25
    expect(screen.getAllByText('₹25').length).toBeGreaterThanOrEqual(1);
  });

  it('handles item with null unit_price', () => {
    const order = createOrderDetail({
      items: [{ id: 'item-1', menu_item_id: 'menu-001', name: 'Test Item', quantity: 2, unit_price: null as unknown as number }],
    });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.getByText('Test Item')).toBeInTheDocument();
    expect(screen.getByText('2')).toBeInTheDocument(); // Quantity cell shows 2
    // The grand total is in the table footer - 2*0 + 25 delivery = 25
    expect(screen.getAllByText('₹25').length).toBeGreaterThanOrEqual(1);
  });

  it('handles item with null modifier', () => {
    const order = createOrderDetail({
      items: [{ id: 'item-1', menu_item_id: 'menu-001', name: 'Test Item', quantity: 2, unit_price: 100, modifier: undefined }],
    });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.getByText('Standard preparation')).toBeInTheDocument();
  });

  it('handles item with null name', () => {
    const order = createOrderDetail({
      items: [{ id: 'item-1', menu_item_id: 'menu-001', name: null as unknown as string, quantity: 2, unit_price: 100 }],
    });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.getByText('Unknown item')).toBeInTheDocument();
  });

  it('handles null address_text', () => {
    const order = createOrderDetail({ address_text: undefined });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.getByText('No address')).toBeInTheDocument();
  });

  it('handles null eta_ready_at', () => {
    const order = createOrderDetail({ eta_ready_at: undefined });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.queryByText(/Ready by/)).not.toBeInTheDocument();
  });

  it('handles null delivery_eta_minutes', () => {
    const order = createOrderDetail({ delivery_eta_minutes: undefined });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.queryByText(/Delivery estimate/)).not.toBeInTheDocument();
  });

  it('handles null rider_name', () => {
    const order = createOrderDetail({ rider_name: undefined });
    render(<OrderDetail order={order} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.queryByText(/Rider:/)).not.toBeInTheDocument();
  });

  it('shows empty state when order is null', () => {
    render(<OrderDetail order={null} onAction={() => {}} onSendConfirmation={() => {}} onClose={() => {}} />);
    expect(screen.getByText('No order selected')).toBeInTheDocument();
    expect(screen.getByText('Click an order from the board to view details')).toBeInTheDocument();
  });
});