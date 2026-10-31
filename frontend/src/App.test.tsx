import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import App from './App';

describe('App component', () => {
  it('renders Order Desk title and panels', async () => {
    globalThis.fetch = vi.fn().mockImplementation(() =>
      Promise.resolve({
        json: () => Promise.resolve({ status: 'ok', database: 'ok' }),
      })
    );
    render(<App />);
    expect(screen.getByText('Order Desk')).toBeInTheDocument();
    expect(screen.getByText('Owner Panel')).toBeInTheDocument();
    expect(screen.getByText('Customer Tracker')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Connected \(DB OK\)/)).toBeInTheDocument();
    });
  });
});

