import { screen } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render } from './setupTests';

// Mock ConnectionBanner to return null (simulate mock mode)
vi.mock('./components/shared/ConnectionBanner', () => ({
  ConnectionBanner: () => null,
}));

import App from './App';

describe('App component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders Order Desk title and panels', async () => {
    render(<App />);
    expect(screen.getByText('Order Desk')).toBeInTheDocument();
    expect(screen.getByText('Owner Panel')).toBeInTheDocument();
    expect(screen.getByText('Place Test Order')).toBeInTheDocument();
  });
});