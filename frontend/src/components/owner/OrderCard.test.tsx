import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { OrderCard } from './OrderCard';
import type { OrderSummary } from '../../types/api';

// Helper to create a base order
const createOrder = (overrides: Partial<OrderSummary> = {}): OrderSummary => ({
  id: 'ORD-1234',
  business_id: 'biz-001',
  customer_id: 'cust-001',
  channel: 'WHATSAPP_VOICE',
  status: 'AWAITING_OWNER',
  items: [
    { id: 'item-1', menu_item_id: 'menu-001', name: 'Test Item', quantity: 2, unit_price: 100 },
  ],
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
  ...overrides,
});

describe('OrderCard component', () => {
  it('renders with items array', () => {
    const order = createOrder();
    render(<OrderCard order={order} isSelected={false} onClick={() => {}} />);
    expect(screen.getByText('2x Test Item')).toBeInTheDocument();
    expect(screen.getByText('₹200')).toBeInTheDocument();
  });

  it('renders with empty items array', () => {
    const order = createOrder({ items: [] });
    render(<OrderCard order={order} isSelected={false} onClick={() => {}} />);
    expect(screen.getByText('No items')).toBeInTheDocument();
    expect(screen.getByText('₹0')).toBeInTheDocument();
    expect(screen.getByText('(0 items)')).toBeInTheDocument();
  });

  it('renders with null items (undefined)', () => {
    const order = createOrder({ items: undefined as unknown as OrderSummary['items'] });
    render(<OrderCard order={order} isSelected={false} onClick={() => {}} />);
    expect(screen.getByText('No items')).toBeInTheDocument();
    expect(screen.getByText('₹0')).toBeInTheDocument();
    expect(screen.getByText('(0 items)')).toBeInTheDocument();
  });

  it('shows flagged badge for CUSTOMER_CHOICE status', () => {
    const order = createOrder({ status: 'CUSTOMER_CHOICE' });
    render(<OrderCard order={order} isSelected={false} onClick={() => {}} />);
    expect(screen.getByText('Flagged')).toBeInTheDocument();
  });

  it('shows flagged badge for NEEDS_HUMAN status', () => {
    const order = createOrder({ status: 'NEEDS_HUMAN' });
    render(<OrderCard order={order} isSelected={false} onClick={() => {}} />);
    expect(screen.getByText('Flagged')).toBeInTheDocument();
  });

  it('does not show flagged badge for normal status', () => {
    const order = createOrder({ status: 'CONFIRMED' });
    render(<OrderCard order={order} isSelected={false} onClick={() => {}} />);
    expect(screen.queryByText('Flagged')).not.toBeInTheDocument();
  });

  it('applies selected styles when isSelected is true', () => {
    const order = createOrder();
    render(<OrderCard order={order} isSelected={true} onClick={() => {}} />);
    const card = screen.getByText('ORD-1234').closest('div[class*="border-l-4"]');
    expect(card).toBeInTheDocument();
  });

  it('displays customer name and masked phone', () => {
    const order = createOrder({ customer_name: 'John Doe', customer_phone: '+91 9876543210' });
    render(<OrderCard order={order} isSelected={false} onClick={() => {}} />);
    expect(screen.getByText('John Doe')).toBeInTheDocument();
    expect(screen.getByText('+91 98XXX XX210')).toBeInTheDocument();
  });

  it('shows language badge', () => {
    const order = createOrder({ language: 'benglish' });
    render(<OrderCard order={order} isSelected={false} onClick={() => {}} />);
    expect(screen.getByText('Benglish')).toBeInTheDocument();
  });
});