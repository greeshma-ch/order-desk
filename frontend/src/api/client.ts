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
  OrderTrackResponse,
  EvalLatestResponse,
  OrderStatus,
  OutboxItem,
  OrderActionRequest,
  OwnerCommandResponse,
  CustomerDialogueResponse,
  OrdersResponse,
  MenuResponse,
  MenuUpdateRequest,
  SettingsUpdateRequest,
  MenuItem,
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

// Helper for FormData requests (audio uploads)
async function fetchFormData<T>(url: string, formData: FormData, options?: RequestInit): Promise<T> {
  const fullUrl = USE_MOCKS ? url : `${API_BASE}${url}`;

  const response = await fetch(fullUrl, {
    method: 'POST',
    body: formData,
    headers: {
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

  return response.json();
}

// ============================================
// Query Keys
// ============================================

export const queryKeys = {
  health: ['health'] as QueryKey,
  credits: ['credits'] as QueryKey,
  orders: (filters?: { status?: OrderStatus; business_id?: number }) =>
    ['orders', filters] as QueryKey,
  order: (id: string) => ['order', id] as QueryKey,
  menu: (business_id?: number) => ['menu', business_id] as QueryKey,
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

  // Orders (now in OpenAPI)
  getOrders: (filters?: { status?: OrderStatus; business_id?: number }) => {
    const params = new URLSearchParams();
    if (filters?.status) params.set('status', filters.status);
    if (filters?.business_id) params.set('business_id', String(filters.business_id));
    const query = params.toString();
    return fetchJson<OrdersResponse>(`/owner/orders${query ? `?${query}` : ''}`);
  },

  getOrder: (id: string) => fetchJson<OrderDetail>(`/owner/orders/${id}`),

  ownerAction: (id: string, action: OrderActionRequest) =>
    fetchJson<OwnerCommandResponse>(`/owner/orders/${id}/action`, {
      method: 'POST',
      body: JSON.stringify(action),
    }),

  approveOutbox: (outboxId: string) =>
    fetchJson<{ success: boolean; outbox: OutboxItem }>(`/outbox/${outboxId}/approve`, {
      method: 'POST',
    }),

  // Menu (now in OpenAPI)
  getMenu: (business_id?: number) => {
    const params = new URLSearchParams();
    if (business_id) params.set('business_id', String(business_id));
    const query = params.toString();
    return fetchJson<MenuResponse>(`/owner/menu${query ? `?${query}` : ''}`);
  },

  updateMenu: (item: MenuUpdateRequest, business_id?: number) => {
    const params = new URLSearchParams();
    if (business_id) params.set('business_id', String(business_id));
    const query = params.toString();
    return fetchJson<MenuItem>(`/owner/menu${query ? `?${query}` : ''}`, {
      method: 'PUT',
      body: JSON.stringify(item),
    });
  },

  // Settings (now in OpenAPI)
  getSettings: (business_id?: number) => {
    const params = new URLSearchParams();
    if (business_id) params.set('business_id', String(business_id));
    const query = params.toString();
    return fetchJson<BusinessSettings>(`/owner/settings${query ? `?${query}` : ''}`);
  },

  updateSettings: (settings: SettingsUpdateRequest, business_id?: number) => {
    const params = new URLSearchParams();
    if (business_id) params.set('business_id', String(business_id));
    const query = params.toString();
    return fetchJson<BusinessSettings>(`/owner/settings${query ? `?${query}` : ''}`, {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
  },

  getOwnerSettings: () => fetchJson<OwnerSettings>('/owner/owner-settings'),

  // Customer (now in OpenAPI)
  customerAudio: (audio: Blob, options?: { business_id?: number; customer_id?: number; lang_pref?: string }) => {
    const formData = new FormData();
    formData.append('file', audio);
    if (options?.business_id) formData.append('business_id', String(options.business_id));
    if (options?.customer_id) formData.append('customer_id', String(options.customer_id));
    if (options?.lang_pref) formData.append('lang_pref', options.lang_pref);
    return fetchFormData<CustomerDialogueResponse>('/customer/audio', formData);
  },

  customerText: (text: string, options?: { business_id?: number; customer_id?: number; lang_pref?: string; provider_msg_id?: string }) =>
    fetchJson<CustomerDialogueResponse>('/customer/text', {
      method: 'POST',
      body: JSON.stringify({ text, ...options }),
    }),

  // Owner Voice/Text (now in OpenAPI)
  ownerAudio: (audio: Blob, options?: { business_id?: number; lang?: string }) => {
    const formData = new FormData();
    formData.append('file', audio);
    if (options?.business_id) formData.append('business_id', String(options.business_id));
    if (options?.lang) formData.append('lang', options.lang);
    return fetchFormData<OwnerCommandResponse>('/owner/audio', formData);
  },

  ownerText: (text: string, options?: { business_id?: number; lang?: string }) =>
    fetchJson<OwnerCommandResponse>('/owner/text', {
      method: 'POST',
      body: JSON.stringify({ text, ...options }),
    }),

  // Simulator (exists in OpenAPI)
  simulatorSend: (data: { text: string; business_id?: number; customer_id?: number; lang_pref?: string; provider_msg_id?: string }) =>
    fetchJson<{ order: OrderSummary }>('/simulator/send', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  // Tracker (now in OpenAPI as GET /api/track/{token})
  track: (token: string) => fetchJson<OrderTrackResponse>(`/track/${token}`),

  // Eval (now in OpenAPI)
  getEvalLatest: () => fetchJson<EvalLatestResponse>('/eval/latest'),

  // Reminders (now in OpenAPI)
  tickReminders: (fake_now?: string) => {
    const params = new URLSearchParams();
    if (fake_now) params.set('fake_now', fake_now);
    const query = params.toString();
    return fetchJson<{ success: boolean }>(`/reminders/tick${query ? `?${query}` : ''}`, {
      method: 'POST',
    });
  },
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
export function useOrders(filters?: { status?: OrderStatus; business_id?: number }) {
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
    mutationFn: ({ id, action }: { id: string; action: OrderActionRequest }) => api.ownerAction(id, action),
    onSuccess: (_, variables) => {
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
      if (data.outbox?.order_id) {
        queryClient.invalidateQueries({ queryKey: queryKeys.order(String(data.outbox.order_id)) });
      }
    },
  });
}

// Menu
export function useMenu(business_id?: number) {
  return useQuery({
    queryKey: queryKeys.menu(business_id),
    queryFn: () => api.getMenu(business_id),
    staleTime: 60000,
  });
}

export function useUpdateMenu() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ item, business_id }: { item: MenuUpdateRequest; business_id?: number }) => api.updateMenu(item, business_id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.menu() });
    },
  });
}

// Settings
export function useSettings(business_id?: number) {
  return useQuery({
    queryKey: queryKeys.settings,
    queryFn: () => api.getSettings(business_id),
    staleTime: 60000,
  });
}

export function useUpdateSettings() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ settings, business_id }: { settings: SettingsUpdateRequest; business_id?: number }) => api.updateSettings(settings, business_id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.settings });
    },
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
    mutationFn: ({ audio, options }: { audio: Blob; options?: { business_id?: number; customer_id?: number; lang_pref?: string } }) =>
      api.customerAudio(audio, options),
  });
}

export function useCustomerText() {
  return useMutation({
    mutationFn: ({ text, options }: { text: string; options?: { business_id?: number; customer_id?: number; lang_pref?: string; provider_msg_id?: string } }) =>
      api.customerText(text, options),
  });
}

export function useOwnerAudio() {
  return useMutation({
    mutationFn: ({ audio, options }: { audio: Blob; options?: { business_id?: number; lang?: string } }) =>
      api.ownerAudio(audio, options),
  });
}

export function useOwnerText() {
  return useMutation({
    mutationFn: ({ text, options }: { text: string; options?: { business_id?: number; lang?: string } }) =>
      api.ownerText(text, options),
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

// Reminders
export function useTickReminders() {
  return useMutation({
    mutationFn: (fake_now?: string) => api.tickReminders(fake_now),
  });
}

// Alias for semantic clarity in Owner Panel
export const useOrderDetail = useOrder;