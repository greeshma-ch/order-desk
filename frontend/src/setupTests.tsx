// Test Setup with MSW
import '@testing-library/jest-dom';
import { afterAll, afterEach, beforeAll, vi } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { server } from './mocks/node';
import React from 'react';
import { render } from '@testing-library/react';

// Mock import.meta.env for vitest - use vi.hoisted to ensure it's available at module load
const mockImportMetaEnv = vi.hoisted(() => ({
  VITE_USE_MOCKS: 'true',
  VITE_API_BASE_URL: '/api',
}));

vi.stubGlobal('import.meta', {
  env: mockImportMetaEnv,
});

// Custom render with QueryClientProvider
const customRender = (ui: React.ReactElement, options?: { wrapper?: React.ComponentType<{ children: React.ReactNode }> }) => {
  const createWrapper = () => {
    const queryClient = new QueryClient({
      defaultOptions: {
        queries: {
          retry: false,
          gcTime: 0,
        },
      },
    });
    return ({ children }: { children: React.ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
  };

  const Wrapper = options?.wrapper || createWrapper();
  return render(ui, { wrapper: Wrapper } as { wrapper: React.ComponentType<{ children: React.ReactNode }> });
};

// Re-export everything from testing-library
// eslint-disable-next-line react-refresh/only-export-components -- test setup file, re-exports testing-library utilities
export * from '@testing-library/react';
// eslint-disable-next-line react-refresh/only-export-components -- test setup file, exports non-component test utilities
export { customRender as render };

// Establish API mocking before all tests
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));

// Reset any request handlers that are declared as a part of our tests
// (i.e. for testing one-time error scenarios)
afterEach(() => server.resetHandlers());

// Clean up after the tests are finished
afterAll(() => server.close());