import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { CustomerTracker } from './CustomerTracker';
import type { OrderTrackResponse } from '../types/api';
import type { UseQueryResult } from '@tanstack/react-query';

// Mock the useTrack hook before importing the component
vi.mock('../api/client', () => ({
  useTrack: vi.fn(() => ({
    data: undefined,
    isLoading: false,
    error: null,
    refetch: vi.fn(),
  })),
}));

import { useTrack } from '../api/client';

describe('CustomerTracker component', () => {
  const mockData: OrderTrackResponse = {
    order_id: 1234,
    status: 'CONFIRMED',
    mode: 'delivery',
    address_text: 'Test Address',
    created_at: '2026-11-08T10:30:00Z',
    eta_ready_at: '2026-11-08T10:50:00Z',
    delivery_eta_minutes: 20,
    rider_name: 'Test Rider',
    timeline: [
      { event_type: 'order_received', at: '2026-11-08T10:30:00Z', description: 'Order received via WhatsApp voice', payload: {} },
      { event_type: 'order_confirmed', at: '2026-11-08T10:35:00Z', description: 'Owner confirmed order', payload: {} },
    ],
    voice_message_urls: ['https://example.com/voice1.mp3', 'https://example.com/voice2.mp3'],
  };

  const createMockResult = (overrides: Partial<UseQueryResult<OrderTrackResponse, Error>> = {}): UseQueryResult<OrderTrackResponse, Error> => ({
    data: mockData,
    isLoading: false,
    isPending: false,
    isError: false,
    isSuccess: true,
    isFetching: false,
    error: null,
    refetch: vi.fn(),
    fetchStatus: 'idle',
    failureCount: 0,
    failureReason: null,
    isPaused: false,
    status: 'success',
    ...overrides,
  } as unknown as UseQueryResult<OrderTrackResponse, Error>);

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders order tracker with full data', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult());

    render(<CustomerTracker token="test-token" />);
    expect(screen.getByText('Order Tracker')).toBeInTheDocument();
    expect(screen.getByText('Order #1234')).toBeInTheDocument();
    expect(screen.getByText('Confirmed')).toBeInTheDocument();
    expect(screen.getByText('Test Address')).toBeInTheDocument();
    expect(screen.getByText('Order received via WhatsApp voice')).toBeInTheDocument();
    expect(screen.getByText('Owner confirmed order')).toBeInTheDocument();
  });

  it('handles empty timeline', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, timeline: [] },
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.getByText('No timeline updates yet.')).toBeInTheDocument();
  });

  it('handles null timeline', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, timeline: null as unknown as OrderTrackResponse['timeline'] },
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.getByText('No timeline updates yet.')).toBeInTheDocument();
  });

  it('handles empty voice_message_urls', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, voice_message_urls: [] },
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.getByText('Voice Updates')).toBeInTheDocument();
    expect(screen.getByText('No voice updates yet')).toBeInTheDocument();
  });

  it('handles null voice_message_urls', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, voice_message_urls: null as unknown as OrderTrackResponse['voice_message_urls'] },
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.getByText('Voice Updates')).toBeInTheDocument();
    expect(screen.getByText('No voice updates yet')).toBeInTheDocument();
  });

  it('shows loading state', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: undefined,
      isLoading: true,
      isPending: true,
      status: 'pending',
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.getByLabelText('Loading order')).toBeInTheDocument();
  });

  it('shows error state with retry button', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: undefined,
      isLoading: false,
      isPending: false,
      isError: true,
      isSuccess: false,
      status: 'error',
      error: new Error('Failed to fetch'),
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.getByText('Unable to Load Order')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Try Again' })).toBeInTheDocument();
  });

  it('shows error state when data is undefined', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: undefined,
      isLoading: false,
      isPending: false,
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.getByText('Unable to Load Order')).toBeInTheDocument();
  });

  it('handles null address_text', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, address_text: null },
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.queryByText('Test Address')).not.toBeInTheDocument();
    // Address section should not render
  });

  it('handles null eta_ready_at', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, eta_ready_at: null },
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.queryByText(/Ready by/)).not.toBeInTheDocument();
  });

  it('handles null delivery_eta_minutes', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, delivery_eta_minutes: null },
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.queryByText(/Delivery estimate/)).not.toBeInTheDocument();
  });

  it('handles null rider_name', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, rider_name: null },
    }));

    render(<CustomerTracker token="test-token" />);
    expect(screen.queryByText(/Rider:/)).not.toBeInTheDocument();
  });

  it('handles empty mode', () => {
    vi.mocked(useTrack).mockReturnValue(createMockResult({
      data: { ...mockData, mode: '' },
    }));

    render(<CustomerTracker token="test-token" />);
    // Mode is capitalized, empty string will just show empty
    expect(screen.getByText('Order #1234')).toBeInTheDocument();
  });
});