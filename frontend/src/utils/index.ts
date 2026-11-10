// Utility Functions for Order Desk Frontend

import type { LanguageCode, OrderStatus, OrderChannel } from '../types/api';

/**
 * Mask phone number to show only last 2 digits
 * Input: +91 98301 44210 or similar
 * Output: +91 98XXX XX210
 */
export function maskPhone(phone: string): string {
  const digits = phone.replace(/\D/g, '');
  if (digits.length < 4) return phone;

  const hasCountryCode = digits.startsWith('91');
  const countryCode = hasCountryCode ? '+91 ' : '';
  const national = hasCountryCode ? digits.slice(2) : digits;

  // For 10-digit national number: show first 2, mask middle 5 as XXX XX, show last 3
  // Format: 98XXX XX210
  if (national.length === 10) {
    const first2 = national.slice(0, 2);
    const middle5 = national.slice(2, 7).replace(/\d/g, 'X');
    const last3 = national.slice(7);
    // Format middle as XXX XX (no space before last 3)
    const maskedMiddle = middle5.slice(0, 3) + ' ' + middle5.slice(3);
    const masked = `${first2}${maskedMiddle}${last3}`;
    return countryCode + masked;
  }

  // Fallback for other lengths: show first 2, mask middle, show last 2
  const visiblePrefix = national.slice(0, 2);
  const maskedMiddle = national.slice(2, -2).replace(/\d/g, 'X');
  const visibleSuffix = national.slice(-2);
  const masked = visiblePrefix + maskedMiddle + visibleSuffix;

  return countryCode + masked;
}

/**
 * Format amount as Indian Rupees
 */
export function formatINR(amount: number): string {
  return `₹${amount.toLocaleString('en-IN')}`;
}

/**
 * Format time in 12-hour format
 */
export function formatTime(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true });
}

/**
 * Format date
 */
export function formatDate(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

/**
 * Format relative time (e.g., "2 mins ago", "Just now")
 */
export function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins} min${diffMins > 1 ? 's' : ''} ago`;
  if (diffHours < 24) return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;
  if (diffDays < 7) return `${diffDays} day${diffDays > 1 ? 's' : ''} ago`;
  return formatDate(dateString);
}

/**
 * Get language label configuration
 */
export interface LanguageLabel {
  code: LanguageCode;
  label: string;
  nativeLabel: string;
  badgeClass: string;
  dotClass: string;
}

export const LANGUAGE_LABELS: Record<LanguageCode, LanguageLabel> = {
  en: {
    code: 'en',
    label: 'EN',
    nativeLabel: 'English',
    badgeClass: 'lang-en',
    dotClass: 'bg-sky-600',
  },
  hi: {
    code: 'hi',
    label: 'हिं',
    nativeLabel: 'हिन्दी',
    badgeClass: 'lang-hi',
    dotClass: 'bg-rose-500',
  },
  bn: {
    code: 'bn',
    label: 'বাং',
    nativeLabel: 'বাংলা',
    badgeClass: 'lang-bn',
    dotClass: 'bg-emerald-600',
  },
  hinglish: {
    code: 'hinglish',
    label: 'Hinglish',
    nativeLabel: 'Hinglish',
    badgeClass: 'lang-hinglish',
    dotClass: 'bg-amber-500',
  },
  benglish: {
    code: 'benglish',
    label: 'Benglish',
    nativeLabel: 'Benglish',
    badgeClass: 'lang-benglish',
    dotClass: 'bg-orange-600',
  },
};

export function getLanguageLabel(code: LanguageCode): LanguageLabel {
  return LANGUAGE_LABELS[code] || LANGUAGE_LABELS.en;
}

/**
 * Get channel badge class
 */
export function getChannelBadgeClass(channel: OrderChannel): string {
  switch (channel) {
    case 'WHATSAPP_VOICE':
      return 'channel-wa-voice';
    case 'WHATSAPP_TEXT':
      return 'channel-wa-text';
    case 'PHONE_CALL':
      return 'channel-call';
    case 'SIMULATOR':
      return 'channel-sim';
    case 'DASHBOARD':
      return 'channel-dashboard';
    default:
      return 'channel-wa-voice';
  }
}

/**
 * Get channel label
 */
export function getChannelLabel(channel: OrderChannel): string {
  switch (channel) {
    case 'WHATSAPP_VOICE':
      return 'WhatsApp Voice';
    case 'WHATSAPP_TEXT':
      return 'WhatsApp Text';
    case 'PHONE_CALL':
      return 'Phone Call';
    case 'SIMULATOR':
      return 'Simulator';
    case 'DASHBOARD':
      return 'Dashboard';
    default:
      return channel;
  }
}

/**
 * Get status badge class
 */
export function getStatusBadgeClass(status: OrderStatus): string {
  switch (status) {
    case 'AWAITING_OWNER':
      return 'badge-pending';
    case 'CONFIRMED':
    case 'PREPARING':
    case 'ALMOST_READY':
      return 'badge-preparing';
    case 'READY':
      return 'badge-ready';
    case 'OUT_FOR_DELIVERY':
      return 'badge-out';
    case 'COMPLETED':
      return 'badge-completed';
    case 'CANCELLED':
    case 'REJECTED':
      return 'badge-cancelled';
    case 'CUSTOMER_CHOICE':
    case 'NEEDS_HUMAN':
      return 'badge-flagged';
    default:
      return 'badge-pending';
  }
}

/**
 * Get status label
 */
export function getStatusLabel(status: OrderStatus): string {
  switch (status) {
    case 'AWAITING_OWNER':
      return 'Awaiting Owner';
    case 'CONFIRMED':
      return 'Confirmed';
    case 'PREPARING':
      return 'Preparing';
    case 'ALMOST_READY':
      return 'Almost Ready';
    case 'READY':
      return 'Ready';
    case 'OUT_FOR_DELIVERY':
      return 'Out for Delivery';
    case 'COMPLETED':
      return 'Completed';
    case 'CANCELLED':
      return 'Cancelled';
    case 'REJECTED':
      return 'Rejected';
    case 'CUSTOMER_CHOICE':
      return 'Customer Choice';
    case 'NEEDS_HUMAN':
      return 'Needs Human';
    default:
      return status;
  }
}

/**
 * Get font class for language
 */
export function getFontClassForLanguage(lang: LanguageCode): string {
  switch (lang) {
    case 'hi':
      return 'font-devanagari';
    case 'bn':
      return 'font-bengali';
    default:
      return 'font-sans';
  }
}

/**
 * Get native script label for language
 */
export function getNativeLanguageLabel(lang: LanguageCode): string {
  return LANGUAGE_LABELS[lang]?.nativeLabel || 'English';
}

/**
 * Debounce function
 */
export function debounce<T extends (...args: unknown[]) => unknown>(
  fn: T,
  delay: number
): (...args: Parameters<T>) => void {
  let timeoutId: ReturnType<typeof setTimeout>;
  return (...args: Parameters<T>) => {
    clearTimeout(timeoutId);
    timeoutId = setTimeout(() => fn(...args), delay);
  };
}

/**
 * Generate unique ID
 */
export function generateId(prefix = 'id'): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

/**
 * Classnames utility (simple version)
 */
export function cn(...classes: (string | boolean | undefined | null)[]): string {
  return classes.filter(Boolean).join(' ');
}

/**
 * Calculate order total
 */
export function calculateOrderTotal(items: Array<{ quantity: number; unit_price: number }>, deliveryFee = 0): number {
  const subtotal = items.reduce((sum, item) => sum + item.quantity * item.unit_price, 0);
  return subtotal + deliveryFee;
}

/**
 * Get initials from name
 */
export function getInitials(name: string): string {
  return name
    .split(' ')
    .map(part => part[0])
    .join('')
    .toUpperCase()
    .slice(0, 2);
}

/**
 * Check if status is in "New" kanban column
 */
export function isNewColumnStatus(status: OrderStatus): boolean {
  return status === 'AWAITING_OWNER' || status === 'CUSTOMER_CHOICE' || status === 'NEEDS_HUMAN';
}

/**
 * Check if status is in "Preparing" kanban column
 */
export function isPreparingColumnStatus(status: OrderStatus): boolean {
  return status === 'CONFIRMED' || status === 'PREPARING' || status === 'ALMOST_READY';
}

/**
 * Check if status is in "Ready" kanban column
 */
export function isReadyColumnStatus(status: OrderStatus): boolean {
  return status === 'READY';
}

/**
 * Check if status is in "Out for Delivery" kanban column
 */
export function isOutForDeliveryColumnStatus(status: OrderStatus): boolean {
  return status === 'OUT_FOR_DELIVERY';
}

/**
 * Get kanban column for status
 */
export function getKanbanColumnForStatus(status: OrderStatus): 'new' | 'preparing' | 'ready' | 'out_for_delivery' {
  if (isNewColumnStatus(status)) return 'new';
  if (isPreparingColumnStatus(status)) return 'preparing';
  if (isReadyColumnStatus(status)) return 'ready';
  return 'out_for_delivery';
}

/**
 * Check if status is flagged (needs attention)
 */
export function isFlaggedStatus(status: OrderStatus): boolean {
  return status === 'CUSTOMER_CHOICE' || status === 'NEEDS_HUMAN';
}