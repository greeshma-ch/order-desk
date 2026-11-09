// API Types for Order Desk Frontend
// Based on SPEC Section 12 and docs/openapi.json from main

// ============================================
// Core Enums
// ============================================

export type OrderStatus =
  | 'AWAITING_OWNER'
  | 'CONFIRMED'
  | 'PREPARING'
  | 'ALMOST_READY'
  | 'READY'
  | 'OUT_FOR_DELIVERY'
  | 'COMPLETED'
  | 'CANCELLED'
  | 'REJECTED'
  | 'CUSTOMER_CHOICE'
  | 'NEEDS_HUMAN';

export type OrderChannel = 'WHATSAPP_VOICE' | 'WHATSAPP_TEXT' | 'PHONE_CALL' | 'SIMULATOR' | 'DASHBOARD';

export type OrderMode = 'pickup' | 'delivery';

export type Party = 'customer' | 'owner';

export type MessageDirection = 'in' | 'out';

export type LanguageCode = 'en' | 'hi' | 'bn' | 'hinglish' | 'benglish';

export type GnaniLanguageHint = 'en-IN' | 'hi-IN' | 'bn-IN';

export type OutboxState = 'draft' | 'approved' | 'sent' | 'failed' | 'cancelled';

export type ReminderType = 'owner_nudge' | 'almost_ready' | 'delay_check';

export type ReminderState = 'pending' | 'done' | 'cancelled';

export type MenuCategory = 'bakery' | 'kitchen';

export type MenuUnit = 'piece' | 'kg' | 'plate';

export type OwnerActionType =
  | 'accept'
  | 'reject'
  | 'unavailable'
  | 'ready'
  | 'out_for_delivery'
  | 'ready_and_dispatch'
  | 'delay'
  | 'relay'
  | 'list'
  | 'summary';

// ============================================
// Kanban Column Mapping (per user feedback)
// ============================================

export const KANBAN_COLUMNS = [
  { id: 'new', title: 'New', statuses: ['AWAITING_OWNER', 'CUSTOMER_CHOICE', 'NEEDS_HUMAN'] as OrderStatus[] },
  { id: 'preparing', title: 'Preparing', statuses: ['CONFIRMED', 'PREPARING', 'ALMOST_READY'] as OrderStatus[] },
  { id: 'ready', title: 'Ready', statuses: ['READY'] as OrderStatus[] },
  { id: 'out_for_delivery', title: 'Out for Delivery', statuses: ['OUT_FOR_DELIVERY'] as OrderStatus[] },
] as const;

export type KanbanColumnId = 'new' | 'preparing' | 'ready' | 'out_for_delivery';

export function getColumnForStatus(status: OrderStatus): KanbanColumnId {
  for (const col of KANBAN_COLUMNS) {
    if (col.statuses.includes(status)) return col.id;
  }
  return 'new';
}

export function isFlaggedStatus(status: OrderStatus): boolean {
  return status === 'CUSTOMER_CHOICE' || status === 'NEEDS_HUMAN';
}

// ============================================
// API Request/Response Types (matching OpenAPI)
// ============================================

export interface HealthResponse {
  status: 'ok' | 'degraded';
  database: 'ok' | 'error';
  version?: string;
}

// --- Customer Endpoints (matching OpenAPI schemas) ---

export interface CustomerTextRequest {
  business_id?: number;
  customer_id?: number;
  text: string;
  lang_pref?: string;
  provider_msg_id?: string | null;
}

export interface CustomerAudioRequest {
  file: Blob;
  business_id?: number;
  customer_id?: number;
  lang_pref?: string;
}

export interface CustomerDialogueResponse {
  reply_text: string;
  reply_audio_base64?: string | null;
  lang: string;
  order_id?: number | null;
  state: string;
  summary?: string | null;
  missing_slot?: string | null;
  clarification_count?: number | null;
}

// --- Owner Endpoints (matching OpenAPI schemas) ---

export interface OwnerTextRequest {
  business_id?: number;
  text: string;
  lang?: string;
}

export interface OwnerAudioRequest {
  file: Blob;
  business_id?: number;
  lang?: string;
}

export interface OrderActionRequest {
  action: OwnerActionType;
  ready_at?: string | null; // ISO 8601
  eta_minutes?: number | null;
  rider?: string | null;
  reason?: string | null;
  item?: string | null;
  minutes?: number | null;
}

export interface OwnerCommandResponse {
  reply_text: string;
  reply_audio_base64?: string | null;
  intent: string;
  order_id?: number | null;
  outbox_id?: number | null;
  state?: string | null;
}

// --- Orders ---

export interface OrderSummary {
  id: string;
  business_id: string;
  customer_id: string;
  channel: OrderChannel;
  status: OrderStatus;
  items: OrderItem[];
  mode: OrderMode;
  address_text?: string;
  requested_at: string;
  eta_ready_at?: string;
  delivery_eta_minutes?: number;
  delivery_eta_at?: string;
  rider_name?: string;
  language: LanguageCode;
  created_at: string;
  updated_at: string;
  // Denormalized for UI convenience
  customer_name?: string;
  customer_phone?: string;
  total_amount?: number;
  confirmed_at?: string;
  preparing_at?: string;
  ready_at?: string;
  out_for_delivery_at?: string;
  delivered_at?: string;
}

export interface OrderItem {
  id: string;
  menu_item_id: string;
  name: string;
  quantity: number;
  unit_price: number;
  modifier?: string;
  variant?: string;
}

export interface OrderDetail extends OrderSummary {
  customer: Customer;
  events: OrderEvent[];
  outbox: OutboxItem[];
  // Transcription fields
  transcript?: string;
  english_gloss?: string;
  // Customer reply preview
  customer_reply?: string;
  customer_reply_text?: string;
}

export interface OrderEvent {
  id: string;
  order_id: string;
  type: string;
  payload: Record<string, unknown>;
  at: string;
}

export interface OutboxItem {
  id: string;
  order_id: string;
  to_party: Party;
  template_key: string;
  slots: Record<string, unknown>;
  rendered_text: string;
  language: LanguageCode;
  state: OutboxState;
  needs_template: boolean;
  created_at: string;
  sent_at?: string;
}

export interface Customer {
  id: string;
  business_id: string;
  display_name: string;
  language_preference: LanguageCode;
  last_inbound_at: string;
  phone_masked: string; // Already masked
}

// --- Menu ---

export interface MenuItem {
  id: string;
  business_id: string;
  name: string;
  aliases: Record<LanguageCode, string[]>;
  category: MenuCategory;
  variants: Record<string, unknown>;
  unit: MenuUnit;
  prep_minutes: number;
  available: boolean;
  price?: number;
}

export interface MenuUpdateRequest {
  name: string;
  category?: string;
  unit?: string;
  prep_minutes?: number;
  available?: boolean;
  price_optional?: number | null;
  aliases?: string[];
}

// --- Settings ---

export interface BusinessSettings {
  business_id: string;
  name: string;
  type: MenuCategory;
  config: Record<string, unknown>;
  auto_send: Record<string, boolean>;
  timezone: string;
}

export interface OwnerSettings {
  language_hints: GnaniLanguageHint[];
  passcode_set: boolean;
}

export interface SettingsUpdateRequest {
  auto_send_json?: string | null;
  tz?: string | null;
}

// --- Tracker Endpoint ---
export interface TrackResponse {
  order: OrderSummary;
  messages: TrackMessage[];
  timeline: TrackTimelineEvent[];
  eta_minutes?: number;
  rider_name?: string;
  can_reply?: boolean;
  reply_expires_at?: string;
}

export interface TrackTimelineEvent {
  status: OrderStatus;
  timestamp: string;
  actor: 'customer' | 'owner';
  note?: string;
}

export interface TrackMessage {
  id: string;
  order_id: string;
  party: Party;
  direction: MessageDirection;
  channel: OrderChannel;
  text: string;
  content_text?: string;
  audio_ref?: string;
  audio_url?: string;
  language: LanguageCode;
  at: string;
  created_at?: string;
  is_read?: boolean;
  duration_seconds?: number;
}

// --- Eval ---
export interface EvalLatestResponse {
  run_id: string;
  started_at: string;
  git_sha: string;
  results: EvalResult[];
}

export interface EvalResult {
  language: LanguageCode;
  snr_db: number;
  metric: 'wer' | 'cer' | 'field_accuracy' | 'exact_order_accuracy' | 'owner_intent_accuracy' | 'entity_accuracy';
  value: number;
  n: number;
}

// ============================================
// Pagination & Lists
// ============================================

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type OrdersResponse = PaginatedResponse<OrderSummary>;
export type MenuResponse = PaginatedResponse<MenuItem>;

// ============================================
// Utility Types
// ============================================

export type LanguageLabel = {
  code: LanguageCode;
  label: string;
  native_label: string;
};

export const LANGUAGES: LanguageLabel[] = [
  { code: 'en', label: 'EN', native_label: 'English' },
  { code: 'hi', label: 'हिं', native_label: 'हिन्दी' },
  { code: 'bn', label: 'বাং', native_label: 'বাংলা' },
  { code: 'hinglish', label: 'Hinglish', native_label: 'Hinglish' },
  { code: 'benglish', label: 'Benglish', native_label: 'Benglish' },
];

export function getLanguageLabel(code: LanguageCode): LanguageLabel {
  return LANGUAGES.find(l => l.code === code) || LANGUAGES[0];
}

export function maskPhone(phone: string): string {
  const digits = phone.replace(/\D/g, '');
  if (digits.length < 4) return phone;
  const countryCode = digits.startsWith('91') ? '+91 ' : '';
  const national = digits.slice(digits.startsWith('91') ? 2 : 0);
  const masked = national.slice(0, -2).replace(/\d/g, 'X') + national.slice(-2);
  return countryCode + masked.replace(/(\d{2})(\d{2})(\d{2})(\d{2})/, '$1 $2 $3 $4').trim();
}

export function formatINR(amount: number): string {
  return `₹${amount.toLocaleString('en-IN')}`;
}

export function formatTime(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true });
}

export function formatDate(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}