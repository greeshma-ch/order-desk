import { screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render } from './setupTests';
import { QueryClient } from '@tanstack/react-query';

// Mock ConnectionBanner to return null (simulate mock mode)
vi.mock('./components/shared/ConnectionBanner', () => ({
  ConnectionBanner: () => null,
}));

import App from './App';

describe('App component', () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: {
        queries: {
          retry: false,
        },
      },
    });
  });

  it('renders Order Desk title and panels', async () => {
    // Mock the health check by providing initial data
    queryClient.setQueryData(['health'], { status: 'ok', database: 'ok' });

    render(<App />, { queryClient });
    expect(screen.getByText('Order Desk')).toBeInTheDocument();
    expect(screen.getByText('Owner Panel')).toBeInTheDocument();
    expect(screen.getByText('Customer Tracker')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Connected \(DB OK\)/)).toBeInTheDocument();
    });
  });
});