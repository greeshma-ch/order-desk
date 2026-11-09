// API Client for Order Desk Frontend
// Uses TanStack Query for data fetching and caching
// Reads VITE_API_BASE_URL and VITE_USE_MOCKS from import.meta.env

import { useQuery, useMutation, useQueryClient, QueryKey } from '@tanstack/react-query';
import type {
  HealthResponse,
  OrderSummary,
  OrderDetail,
  BusinessSettings,
  OwnerSettings,
  TrackResponse,
  EvalLatestResponse,
  LanguageCode,
  OrderStatus,
  OrderChannel,
  OutboxItem,
  OwnerActionRequest,
  OwnerActionResponse,
  CustomerOrderResponse,
  OrdersResponse,
  MenuResponse,
} from '../types/api';

// ============================================
// Base API Configuration
// ============================================

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';
const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === 'true';

class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public data?: unknown
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  // When using mocks, MSW intercepts at the original path (/api/...)
  // When not using mocks, we prepend the API base URL
  const fullUrl = USE_MOCKS ? url : `${API_BASE}${url}`;

  const response = await fetch(fullUrl, {
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
    ...options,
  });

  if (!response.ok) {
    let errorData: unknown;
    try {
      errorData = await response.json();
    } catch {
      errorData = await response.text();
    }
    throw new ApiError(
      `API Error: ${response.status} ${response.statusText}`,
      response.status,
      errorData
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

// ============================================
// Query Keys
// ============================================

export const queryKeys = {
  health: ['health'] as QueryKey,
  credits: ['credits'] as QueryKey,
  orders: (filters?: { status?: OrderStatus; channel?: OrderChannel; language?: LanguageCode; page?: number; pageSize?: number }) =>
    ['orders', filters] as QueryKey,
  order: (id: string) => ['order', id] as QueryKey,
  menu: (filters?: { available?: boolean; page?: number; pageSize?: number }) =>
    ['menu', filters] as QueryKey,
  settings: ['settings'] as QueryKey,
  ownerSettings: ['owner-settings'] as QueryKey,
  track: (token: string) => ['track', token] as QueryKey,
  eval: ['eval', 'latest'] as QueryKey,
};

// ============================================
// API Functions
// ============================================

export const api = {
  // Health (exists in OpenAPI)
  health: () => fetchJson<HealthResponse>('/health'),

  // Credits (exists in OpenAPI)
  credits: () => fetchJson<{ total: number; used: number; remaining: number }>('/admin/credits'),

  // Orders (not yet in OpenAPI - will use mocks until backend implements)
  getOrders: (filters?: { status?: OrderStatus; channel?: OrderChannel; language?: LanguageCode; page?: number; pageSize?: number }) => {
    const params = new URLSearchParams();
    if (filters?.status) params.set('status', filters.status);
    if (filters?.channel) params.set('channel', filters.channel);
    if (filters?.language) params.set('language', filters.language);
    if (filters?.page) params.set('page', String(filters.page));
    if (filters?.pageSize) params.set('page_size', String(filters.pageSize));
    const query = params.toString();
    return fetchJson<OrdersResponse>(`/owner/orders${query ? `?${query}` : ''}`);
  },

  getOrder: (id: string) => fetchJson<OrderDetail>(`/owner/orders/${id}`),

  ownerAction: (id: string, action: OwnerActionRequest) =>
    fetchJson<OwnerActionResponse>(`/owner/orders/${id}/action`, {
      method: 'POST',
      body: JSON.stringify(action),
    }),

  approveOutbox: (id: string) =>
    fetchJson<{ success: boolean; outbox: OutboxItem }>(`/outbox/${id}/approve`, {
      method: 'POST',
    }),

  // Menu (not yet in OpenAPI)
  getMenu: (filters?: { available?: boolean; page?: number; pageSize?: number }) => {
    const params = new URLSearchParams();
    if (filters?.available !== undefined) params.set('available', String(filters.available));
    if (filters?.page) params.set('page', String(filters.page));
    if (filters?.pageSize) params.set('page_size', String(filters.pageSize));
    const query = params.toString();
    return fetchJson<MenuResponse>(`/owner/menu${query ? `?${query}` : ''}`);
  },

  // Settings (not yet in OpenAPI)
  getSettings: () => fetchJson<BusinessSettings>('/owner/settings'),
  getOwnerSettings: () => fetchJson<OwnerSettings>('/owner/owner-settings'),

  // Customer (Simulator) - not yet in OpenAPI
  customerAudio: (audio: Blob, languageHint?: string) => {
    const formData = new FormData();
    formData.append('audio', audio);
    if (languageHint) formData.append('language_hint', languageHint);
    return fetchJson<CustomerOrderResponse>('/customer/audio', {
      method: 'POST',
      body: formData,
      headers: {}, // Let browser set Content-Type for FormData
    });
  },

  customerText: (text: string, languageHint?: LanguageCode) =>
    fetchJson<CustomerOrderResponse>('/customer/text', {
      method: 'POST',
      body: JSON.stringify({ text, language_hint: languageHint }),
    }),

  // Owner Voice/Text - not yet in OpenAPI
  ownerAudio: (audio: Blob, languageHint?: string) => {
    const formData = new FormData();
    formData.append('audio', audio);
    if (languageHint) formData.append('language_hint', languageHint);
    return fetchJson<{ transcript: string; detected_language: string }>('/owner/audio', {
      method: 'POST',
      body: formData,
      headers: {},
    });
  },

  ownerText: (text: string) =>
    fetchJson<{ transcript: string; detected_language: string }>('/owner/text', {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),

  // Simulator (exists in OpenAPI as /api/simulator/send)
  simulatorSend: (data: { text: string; channel: OrderChannel; language: LanguageCode; customer_name: string; phone: string; address: string }) =>
    fetchJson<{ order: OrderSummary }>('/simulator/send', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  // Tracker
  track: (token: string) => fetchJson<TrackResponse>(`/track/${token}`),

  // Eval
  getEvalLatest: () => fetchJson<EvalLatestResponse>('/eval/latest'),
};

// ============================================
// TanStack Query Hooks
// ============================================

// Health
export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: api.health,
    refetchInterval: 30000,
    staleTime: 10000,
  });
}

// Credits
export function useCredits() {
  return useQuery({
    queryKey: queryKeys.credits,
    queryFn: api.credits,
    refetchInterval: 60000,
    staleTime: 30000,
  });
}

// Orders
export function useOrders(filters?: { status?: OrderStatus; channel?: OrderChannel; language?: LanguageCode; page?: number; pageSize?: number }) {
  return useQuery({
    queryKey: queryKeys.orders(filters),
    queryFn: () => api.getOrders(filters),
    staleTime: 5000,
  });
}

export function useOrder(id: string) {
  return useQuery({
    queryKey: queryKeys.order(id),
    queryFn: () => api.getOrder(id),
    enabled: !!id,
    staleTime: 5000,
  });
}

export function useOwnerAction() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, action }: { id: string; action: OwnerActionRequest }) => api.ownerAction(id, action),
    onSuccess: (_, variables) => {
      // Invalidate order and orders list
      queryClient.invalidateQueries({ queryKey: queryKeys.order(variables.id) });
      queryClient.invalidateQueries({ queryKey: queryKeys.orders() });
    },
  });
}

export function useApproveOutbox() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => api.approveOutbox(id),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.orders() });
      // Find the order ID from the outbox item
      if (data.outbox?.order_id) {
        queryClient.invalidateQueries({ queryKey: queryKeys.order(data.outbox.order_id) });
      }
    },
  });
}

// Menu
export function useMenu(filters?: { available?: boolean; page?: number; pageSize?: number }) {
  return useQuery({
    queryKey: queryKeys.menu(filters),
    queryFn: () => api.getMenu(filters),
    staleTime: 60000,
  });
}

// Settings
export function useSettings() {
  return useQuery({
    queryKey: queryKeys.settings,
    queryFn: api.getSettings,
    staleTime: 60000,
  });
}

export function useOwnerSettings() {
  return useQuery({
    queryKey: queryKeys.ownerSettings,
    queryFn: api.getOwnerSettings,
    staleTime: 60000,
  });
}

// Simulator
export function useSimulatorSend() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: api.simulatorSend,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.orders() });
    },
  });
}

export function useCustomerAudio() {
  return useMutation({
    mutationFn: ({ audio, languageHint }: { audio: Blob; languageHint?: string }) => api.customerAudio(audio, languageHint),
  });
}

export function useCustomerText() {
  return useMutation({
    mutationFn: ({ text, languageHint }: { text: string; languageHint?: LanguageCode }) => api.customerText(text, languageHint),
  });
}

export function useOwnerAudio() {
  return useMutation({
    mutationFn: ({ audio, languageHint }: { audio: Blob; languageHint?: string }) => api.ownerAudio(audio, languageHint),
  });
}

export function useOwnerText() {
  return useMutation({
    mutationFn: (text: string) => api.ownerText(text),
  });
}

// Tracker
export function useTrack(token: string) {
  return useQuery({
    queryKey: queryKeys.track(token),
    queryFn: () => api.track(token),
    enabled: !!token,
    staleTime: 10000,
    refetchInterval: 15000,
  });
}

// Eval
export function useEvalLatest() {
  return useQuery({
    queryKey: queryKeys.eval,
    queryFn: api.getEvalLatest,
    staleTime: 60000,
  });
}

// Alias for semantic clarity in Owner Panel
export const useOrderDetail = useOrder;