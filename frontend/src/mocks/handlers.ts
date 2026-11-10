// MSW Handlers for Order Desk API Mocking
// Based on SPEC Section 12 and docs/openapi.json from main

import { http, HttpResponse } from 'msw';
import type {
  HealthResponse,
  OrderSummary,
  OrderDetail,
  Customer,
  MenuItem,
  BusinessSettings,
  OwnerSettings,
  TrackResponse,
  TrackMessage,
  TrackTimelineEvent,
  EvalLatestResponse,
  EvalResult,
  LanguageCode,
  OrderStatus,
  OutboxItem,
  OrderEvent,
  OrderActionRequest,
  OwnerCommandResponse,
  CustomerDialogueResponse,
  CustomerTextRequest,
  OwnerTextRequest,
  MenuUpdateRequest,
  SettingsUpdateRequest,
} from '../types/api';

// ============================================
// Mock Data
// ============================================

const MOCK_BUSINESS_ID = 'biz-001';

const MOCK_CUSTOMERS: Customer[] = [
  {
    id: 'cust-001',
    business_id: MOCK_BUSINESS_ID,
    display_name: 'Rohan Chatterjee',
    language_preference: 'benglish',
    last_inbound_at: '2026-11-08T10:30:00Z',
    phone_masked: '+91 98XXX XX210',
  },
  {
    id: 'cust-002',
    business_id: MOCK_BUSINESS_ID,
    display_name: 'Vikramaditya Sharma',
    language_preference: 'hinglish',
    last_inbound_at: '2026-11-08T10:27:00Z',
    phone_masked: '+91 98XXX XX905',
  },
  {
    id: 'cust-003',
    business_id: MOCK_BUSINESS_ID,
    display_name: 'Anuradha Sen',
    language_preference: 'bn',
    last_inbound_at: '2026-11-08T10:23:00Z',
    phone_masked: '+91 94XXX XX298',
  },
  {
    id: 'cust-004',
    business_id: MOCK_BUSINESS_ID,
    display_name: 'Rajeshwari Verma',
    language_preference: 'hi',
    last_inbound_at: '2026-11-08T10:18:00Z',
    phone_masked: '+91 99XXX XX321',
  },
  {
    id: 'cust-005',
    business_id: MOCK_BUSINESS_ID,
    display_name: 'Aarav Mehta',
    language_preference: 'en',
    last_inbound_at: '2026-11-08T10:11:00Z',
    phone_masked: '+91 98XXX XX712',
  },
];

const MOCK_MENU: MenuItem[] = [
  {
    id: 'menu-001',
    business_id: MOCK_BUSINESS_ID,
    name: 'Kolkata Mutton Biryani (Full)',
    aliases: {
      en: ['mutton biryani', 'kacchi biryani'],
      hi: ['मटन बिरयानी', 'कच्ची बिरयानी'],
      bn: ['মাটন বিরিয়ানি', 'কাচ্চি বিরিয়ানি'],
      hinglish: ['mutton biriyani', 'kacchi biryani', 'mutton biryani'],
      benglish: ['mangshor biriyani', 'kacchi biriyani', 'mutton biryani'],
    },
    category: 'kitchen',
    variants: { spice: ['mild', 'medium', 'hot', 'extra hot'] },
    unit: 'plate',
    prep_minutes: 25,
    available: true,
    price: 320,
  },
  {
    id: 'menu-002',
    business_id: MOCK_BUSINESS_ID,
    name: 'Special Chicken Biryani',
    aliases: {
      en: ['chicken biryani', 'special chicken biryani'],
      hi: ['चिकन बिरयानी', 'स्पेशल चिकन बिरयानी'],
      bn: ['চিকেন বিরিয়ানি', 'স্পেশাল চিকেন বিরিয়ানি'],
      hinglish: ['chicken biriyani', 'murgi biriyani', 'chicken dum biryani'],
      benglish: ['chicken biriyani', 'murgi biriyani'],
    },
    category: 'kitchen',
    variants: { spice: ['mild', 'medium', 'hot'] },
    unit: 'plate',
    prep_minutes: 20,
    available: true,
    price: 240,
  },
  {
    id: 'menu-003',
    business_id: MOCK_BUSINESS_ID,
    name: 'Koraishutir Kochuri (4 Pcs) + Aloor Dom',
    aliases: {
      en: ['kochuri', 'koraishutir kochuri', 'kachori'],
      hi: ['कचौड़ी', 'कोराईशुतिर कचौड़ी'],
      bn: ['কচুরি', 'কড়াইশুঁটির কচুরি', 'হিংয়ের কচুরি'],
      hinglish: ['kachori', 'kochuri', 'koraishutir kochuri', 'hinger kochuri'],
      benglish: ['kachuri', 'kochuri', 'koraishutir kochuri'],
    },
    category: 'bakery',
    variants: {},
    unit: 'plate',
    prep_minutes: 15,
    available: true,
    price: 90,
  },
  {
    id: 'menu-004',
    business_id: MOCK_BUSINESS_ID,
    name: 'Crispy Masala Dosa',
    aliases: {
      en: ['masala dosa', 'dosa', 'crispy dosa'],
      hi: ['मसाला डोसा', 'डोसा'],
      bn: ['মাসালা ধোসা', 'ধোসা'],
      hinglish: ['masala dosa', 'dosa'],
      benglish: ['masala dosa', 'dosa'],
    },
    category: 'kitchen',
    variants: {},
    unit: 'piece',
    prep_minutes: 10,
    available: true,
    price: 110,
  },
  {
    id: 'menu-005',
    business_id: MOCK_BUSINESS_ID,
    name: 'Kolkata Phuchka / Pani Puri (12 Pcs)',
    aliases: {
      en: ['phuchka', 'pani puri', 'golgappa', 'puchka'],
      hi: ['फुचका', 'पानी पूरी', 'गोलगप्पा'],
      bn: ['ফুচকা', 'পানি পুরি', 'গোলগাপ্পা'],
      hinglish: ['phuchka', 'pani puri', 'golgappa'],
      benglish: ['phuchka', 'pani puri', 'golguppa'],
    },
    category: 'bakery',
    variants: { water: ['regular', 'extra tangy', 'separate'] },
    unit: 'plate',
    prep_minutes: 10,
    available: true,
    price: 60,
  },
  {
    id: 'menu-006',
    business_id: MOCK_BUSINESS_ID,
    name: 'Double Egg Chicken Kathi Roll',
    aliases: {
      en: ['egg chicken roll', 'kathi roll', 'double egg chicken roll', 'chicken roll'],
      hi: ['एग चिकन रोल', 'काठी रोल', 'डबल एग चिकन रोल'],
      bn: ['এগ চিকেন রোল', 'কাঠি রোল', 'ডাবল এগ চিকেন রোল'],
      hinglish: ['egg chicken roll', 'kathi roll', 'double egg chicken roll'],
      benglish: ['egg chicken roll', 'kathi roll'],
    },
    category: 'kitchen',
    variants: { onion: ['regular', 'less', 'none'] },
    unit: 'piece',
    prep_minutes: 8,
    available: true,
    price: 130,
  },
  {
    id: 'menu-007',
    business_id: MOCK_BUSINESS_ID,
    name: 'Burhani Boondi Raita',
    aliases: {
      en: ['raita', 'boondi raita', 'dahi raita'],
      hi: ['रायता', 'बूंदी रायता', 'दही रायता'],
      bn: ['রায়তা', 'বুন্দি রায়তা', 'দই রায়তা'],
      hinglish: ['raita', 'boondi raita', 'dahi raita'],
      benglish: ['raita', 'boondi raita'],
    },
    category: 'bakery',
    variants: {},
    unit: 'piece',
    prep_minutes: 2,
    available: true,
    price: 45,
  },
  {
    id: 'menu-008',
    business_id: MOCK_BUSINESS_ID,
    name: 'Nabadwip Mishti Doi (Matka 250g)',
    aliases: {
      en: ['mishti doi', 'misti doi', 'sweet curd', 'curd'],
      hi: ['मिष्टी दोई', 'मिठी दही', 'दही'],
      bn: ['মিষ্টি দই', 'মিষ্টি দই', 'লাল দই'],
      hinglish: ['mishti doi', 'misti doi', 'sweet curd'],
      benglish: ['mishti doi', 'misti doi', 'lal doi'],
    },
    category: 'bakery',
    variants: {},
    unit: 'piece',
    prep_minutes: 0,
    available: true,
    price: 80,
  },
  {
    id: 'menu-009',
    business_id: MOCK_BUSINESS_ID,
    name: 'Baked Nolen Gurer Rosogolla (4 Pcs)',
    aliases: {
      en: ['rosogolla', 'rasgulla', 'baked rosogolla', 'nolen gur rosogolla'],
      hi: ['रसगुल्ला', 'बेक्ड रसगुल्ला', 'नोलेन गुर रसगुल्ला'],
      bn: ['রসগোল্লা', 'বেকড রসগোল্লা', 'নোলেন গুড়ের রসগোল্লা'],
      hinglish: ['rosogolla', 'rasgulla', 'baked rosogolla'],
      benglish: ['rosogolla', 'rasgulla', 'baked rosogolla'],
    },
    category: 'bakery',
    variants: {},
    unit: 'piece',
    prep_minutes: 0,
    available: false,
    price: 100,
  },
  {
    id: 'menu-010',
    business_id: MOCK_BUSINESS_ID,
    name: 'Kesaria Kullad Masala Chai',
    aliases: {
      en: ['chai', 'masala chai', 'kullad chai', 'tea'],
      hi: ['चाय', 'मसाला चाय', 'कुल्हड़ चाय'],
      bn: ['চা', 'মসলা চা', 'কুলহাড় চা'],
      hinglish: ['chai', 'cha', 'masala chai', 'kullad chai'],
      benglish: ['cha', 'masala cha', 'kullad cha'],
    },
    category: 'bakery',
    variants: {},
    unit: 'piece',
    prep_minutes: 3,
    available: true,
    price: 30,
  },
];

// Generate mock orders
const MOCK_ORDERS: OrderSummary[] = [
  {
    id: 'ORD-8942',
    business_id: MOCK_BUSINESS_ID,
    customer_id: 'cust-001',
    channel: 'WHATSAPP_VOICE',
    status: 'AWAITING_OWNER',
    items: [
      { id: 'item-001', menu_item_id: 'menu-003', name: 'Koraishutir Kochuri (4 Pcs) + Aloor Dom', quantity: 2, unit_price: 90, modifier: 'Aloor dom ektu jhal (Spicy)' },
      { id: 'item-002', menu_item_id: 'menu-008', name: 'Nabadwip Mishti Doi (Matka 250g)', quantity: 2, unit_price: 80, modifier: 'Chilled' },
    ],
    mode: 'delivery',
    address_text: 'Flat 4B, Sunny Park Apartments, Ballygunge Phari',
    requested_at: '2026-11-08T10:30:00Z',
    eta_ready_at: '2026-11-08T10:50:00Z',
    delivery_eta_minutes: 20,
    rider_name: undefined,
    language: 'benglish',
    created_at: '2026-11-08T10:30:00Z',
    updated_at: '2026-11-08T10:30:00Z',
  },
  {
    id: 'ORD-8941',
    business_id: MOCK_BUSINESS_ID,
    customer_id: 'cust-002',
    channel: 'WHATSAPP_VOICE',
    status: 'AWAITING_OWNER',
    items: [
      { id: 'item-003', menu_item_id: 'menu-001', name: 'Kolkata Mutton Biryani (Full)', quantity: 2, unit_price: 320, modifier: 'Extra spicy + Extra Aloo' },
      { id: 'item-004', menu_item_id: 'menu-007', name: 'Burhani Boondi Raita', quantity: 1, unit_price: 45, modifier: 'Regular' },
    ],
    mode: 'delivery',
    address_text: 'Shop 12, Ground Floor, Metro Plaza Market, Gate 2',
    requested_at: '2026-11-08T10:27:00Z',
    eta_ready_at: '2026-11-08T10:52:00Z',
    delivery_eta_minutes: 25,
    rider_name: undefined,
    language: 'hinglish',
    created_at: '2026-11-08T10:27:00Z',
    updated_at: '2026-11-08T10:27:00Z',
  },
  {
    id: 'ORD-8940',
    business_id: MOCK_BUSINESS_ID,
    customer_id: 'cust-003',
    channel: 'PHONE_CALL',
    status: 'AWAITING_OWNER',
    items: [
      { id: 'item-005', menu_item_id: 'menu-006', name: 'Double Egg Chicken Kathi Roll', quantity: 3, unit_price: 130, modifier: 'Less raw onion' },
      { id: 'item-006', menu_item_id: 'menu-005', name: 'Kolkata Phuchka / Pani Puri (12 Pcs)', quantity: 2, unit_price: 60, modifier: 'Tetul jol alada (Tamarind water separate)' },
    ],
    mode: 'delivery',
    address_text: '14/2 Dover Lane, Near Post Office (Red Gate)',
    requested_at: '2026-11-08T10:23:00Z',
    eta_ready_at: '2026-11-08T10:48:00Z',
    delivery_eta_minutes: 25,
    rider_name: undefined,
    language: 'bn',
    created_at: '2026-11-08T10:23:00Z',
    updated_at: '2026-11-08T10:23:00Z',
  },
  {
    id: 'ORD-8939',
    business_id: MOCK_BUSINESS_ID,
    customer_id: 'cust-004',
    channel: 'WHATSAPP_TEXT',
    status: 'AWAITING_OWNER',
    items: [
      { id: 'item-007', menu_item_id: 'menu-004', name: 'Crispy Masala Dosa', quantity: 2, unit_price: 110, modifier: 'Extra Sambar' },
      { id: 'item-008', menu_item_id: 'menu-010', name: 'Kesaria Kullad Masala Chai', quantity: 4, unit_price: 30, modifier: 'Hot flask pack' },
    ],
    mode: 'delivery',
    address_text: 'B-204, Shanti Niketan Society, MG Road',
    requested_at: '2026-11-08T10:18:00Z',
    eta_ready_at: '2026-11-08T10:33:00Z',
    delivery_eta_minutes: 15,
    rider_name: undefined,
    language: 'hi',
    created_at: '2026-11-08T10:18:00Z',
    updated_at: '2026-11-08T10:18:00Z',
  },
  {
    id: 'ORD-8938',
    business_id: MOCK_BUSINESS_ID,
    customer_id: 'cust-005',
    channel: 'WHATSAPP_VOICE',
    status: 'CONFIRMED',
    items: [
      { id: 'item-009', menu_item_id: 'menu-002', name: 'Special Chicken Biryani', quantity: 2, unit_price: 240, modifier: 'Cutlery included' },
      { id: 'item-010', menu_item_id: 'menu-006', name: 'Double Egg Chicken Kathi Roll', quantity: 2, unit_price: 130, modifier: 'Minimal oil' },
    ],
    mode: 'delivery',
    address_text: 'WeWork Co-Working, 5th Floor Desk 14',
    requested_at: '2026-11-08T10:11:00Z',
    eta_ready_at: '2026-11-08T10:31:00Z',
    delivery_eta_minutes: 20,
    rider_name: 'Rajesh',
    language: 'en',
    created_at: '2026-11-08T10:11:00Z',
    updated_at: '2026-11-08T10:25:00Z',
  },
];

const MOCK_OUTBOX: OutboxItem[] = [
  {
    id: 'outbox-001',
    order_id: 'ORD-8938',
    to_party: 'customer',
    template_key: 'confirm_delivery_20min',
    slots: { customer_name: 'Aarav', items: '2x Special Chicken Biryani, 2x Double Egg Chicken Roll', total: 770, eta_minutes: 20, rider_name: 'Rajesh' },
    rendered_text: 'Hello Aarav! Your order is confirmed by the owner ✅ It will be delivered fresh in 20 minutes. Total bill: ₹770 via UPI.',
    language: 'en',
    state: 'sent',
    needs_template: false,
    created_at: '2026-11-08T10:25:00Z',
    sent_at: '2026-11-08T10:25:00Z',
  },
];

const MOCK_EVENTS: OrderEvent[] = [
  { id: 'evt-001', order_id: 'ORD-8942', type: 'customer_order_received', payload: { channel: 'WHATSAPP_VOICE', transcript: 'Dada, 4 ta kachori aar 2 to mishti doi pathiye din' }, at: '2026-11-08T10:30:00Z' },
  { id: 'evt-002', order_id: 'ORD-8942', type: 'order_parsed', payload: { items: 2, missing_slots: [] }, at: '2026-11-08T10:30:05Z' },
];

const MOCK_MESSAGES: TrackMessage[] = [
  {
    id: 'msg-001',
    order_id: 'ORD-8942',
    party: 'customer',
    direction: 'in',
    channel: 'WHATSAPP_VOICE',
    text: 'Dada, 4 ta kachori aar 2 to mishti doi pathiye din, taratari! Aar kachori-r aloor dom ta ektu jhal korben.',
    language: 'benglish',
    at: '2026-11-08T10:30:00Z',
  },
];

const MOCK_EVAL: EvalResult[] = [
  { language: 'hinglish', snr_db: 20, metric: 'wer', value: 0.08, n: 10 },
  { language: 'hinglish', snr_db: 20, metric: 'cer', value: 0.05, n: 10 },
  { language: 'hinglish', snr_db: 20, metric: 'field_accuracy', value: 0.92, n: 10 },
  { language: 'benglish', snr_db: 20, metric: 'wer', value: 0.12, n: 10 },
  { language: 'benglish', snr_db: 20, metric: 'cer', value: 0.08, n: 10 },
  { language: 'benglish', snr_db: 20, metric: 'field_accuracy', value: 0.88, n: 10 },
  { language: 'hi', snr_db: 20, metric: 'wer', value: 0.06, n: 10 },
  { language: 'bn', snr_db: 20, metric: 'wer', value: 0.10, n: 10 },
  { language: 'en', snr_db: 20, metric: 'wer', value: 0.04, n: 10 },
];

// ============================================
// Helper Functions
// ============================================

function getOrderById(id: string): OrderSummary | undefined {
  return MOCK_ORDERS.find(o => o.id === id);
}

function getCustomerById(id: string): Customer | undefined {
  return MOCK_CUSTOMERS.find(c => c.id === id);
}

function filterOrders(orders: OrderSummary[], filters: { status?: OrderStatus; business_id?: number }): OrderSummary[] {
  return orders.filter(o => {
    if (filters.status && o.status !== filters.status) return false;
    if (filters.business_id && o.business_id !== String(filters.business_id)) return false;
    return true;
  });
}

// ============================================
// Handlers (matching OpenAPI paths)
// ============================================

export const handlers = [
  // Health
  http.get('/api/health', () => {
    return HttpResponse.json<HealthResponse>({
      status: 'ok',
      database: 'ok',
      version: '0.1.0',
    });
  }),

  // Credits
  http.get('/api/admin/credits', () => {
    return HttpResponse.json({
      total: 5000,
      used: 1247,
      remaining: 3753,
    });
  }),

  // Orders List
  http.get('/api/owner/orders', ({ request }) => {
    const url = new URL(request.url);
    const status = url.searchParams.get('status') as OrderStatus | null;
    const business_id = url.searchParams.get('business_id');
    const page = parseInt(url.searchParams.get('page') || '1');
    const pageSize = parseInt(url.searchParams.get('page_size') || '20');

    let orders = filterOrders(MOCK_ORDERS, { status: status || undefined, business_id: business_id ? parseInt(business_id) : undefined });
    orders = orders.sort((a, b) => new Date(b.requested_at).getTime() - new Date(a.requested_at).getTime());

    const start = (page - 1) * pageSize;
    const items = orders.slice(start, start + pageSize);

    return HttpResponse.json({
      items,
      total: orders.length,
      page,
      page_size: pageSize,
    });
  }),

  // Order Detail
  http.get('/api/owner/orders/:id', ({ params }) => {
    const order = getOrderById(params.id as string);
    if (!order) {
      return HttpResponse.json({ error: 'Order not found' }, { status: 404 });
    }

    const customer = getCustomerById(order.customer_id);
    const events = MOCK_EVENTS.filter(e => e.order_id === order.id);
    const outbox = MOCK_OUTBOX.filter(o => o.order_id === order.id);

    return HttpResponse.json<OrderDetail>({
      ...order,
      customer: customer!,
      events,
      outbox,
    });
  }),

  // Owner Action (matching OpenAPI OrderActionRequest schema)
  http.post('/api/owner/orders/:id/action', async ({ params, request }) => {
    const order = getOrderById(params.id as string);
    if (!order) {
      return HttpResponse.json({ error: 'Order not found' }, { status: 404 });
    }

    const body = await request.json() as OrderActionRequest;

    const action = body.action;
    let reply_text = '';
    let intent = action;
    let order_id: number | null = parseInt(order.id.replace('ORD-', '')) || null;
    let outbox_id: number | null = Date.now();
    let state: string | null = order.status;

    switch (action) {
      case 'accept':
        reply_text = `Order ${order.id} accepted. Ready in ${body.minutes || 20} minutes.`;
        state = 'CONFIRMED';
        break;
      case 'reject':
        reply_text = `Order ${order.id} rejected. Reason: ${body.reason || 'Not specified'}.`;
        state = 'REJECTED';
        break;
      case 'unavailable':
        reply_text = `Item ${body.item || 'unknown'} marked unavailable for order ${order.id}.`;
        state = 'CUSTOMER_CHOICE';
        break;
      case 'ready':
        reply_text = `Order ${order.id} marked ready for ${body.eta_minutes ? body.eta_minutes + ' minutes' : 'pickup'}.`;
        state = 'READY';
        break;
      case 'out_for_delivery':
        reply_text = `Order ${order.id} out for delivery. ETA ${body.eta_minutes} minutes. Rider: ${body.rider || 'assigned'}.`;
        state = 'OUT_FOR_DELIVERY';
        break;
      case 'ready_and_dispatch':
        reply_text = `Order ${order.id} ready and dispatched. ETA ${body.eta_minutes} minutes. Rider: ${body.rider || 'assigned'}.`;
        state = 'OUT_FOR_DELIVERY';
        break;
      case 'delay':
        reply_text = `Order ${order.id} delayed by ${body.minutes} minutes.`;
        break;
      case 'relay':
        reply_text = `Relay message sent to customer for order ${order.id}: ${body.reason || ''}`;
        break;
      case 'list':
        reply_text = `Found ${MOCK_ORDERS.filter(o => o.status === 'AWAITING_OWNER').length} pending orders.`;
        break;
      case 'summary':
        reply_text = `Today: ${MOCK_ORDERS.length} orders, ${MOCK_ORDERS.reduce((sum, o) => sum + o.items.reduce((s, i) => s + i.quantity * i.unit_price, 0), 0)} total.`;
        break;
    }

    // Update mock order status if applicable
    if (['accept', 'reject', 'unavailable', 'ready', 'out_for_delivery', 'ready_and_dispatch'].includes(action)) {
      order.status = state as OrderStatus;
      order.updated_at = new Date().toISOString();
    }

    return HttpResponse.json<OwnerCommandResponse>({
      reply_text,
      reply_audio_base64: null,
      intent,
      order_id,
      outbox_id,
      state,
    });
  }),

  // Outbox Approve
  http.post('/api/outbox/:id/approve', ({ params }) => {
    const outbox = MOCK_OUTBOX.find(o => o.id === params.id);
    if (!outbox) {
      return HttpResponse.json({ error: 'Outbox item not found' }, { status: 404 });
    }
    outbox.state = 'sent';
    outbox.sent_at = new Date().toISOString();
    return HttpResponse.json({ success: true, outbox });
  }),

  // Menu
  http.get('/api/owner/menu', ({ request }) => {
    const url = new URL(request.url);
    const business_id = url.searchParams.get('business_id');
    const page = parseInt(url.searchParams.get('page') || '1');
    const pageSize = parseInt(url.searchParams.get('page_size') || '50');

    let items = MOCK_MENU;
    if (business_id) items = items.filter(i => i.business_id === business_id);

    const start = (page - 1) * pageSize;
    const paginated = items.slice(start, start + pageSize);

    return HttpResponse.json({
      items: paginated,
      total: items.length,
      page,
      page_size: pageSize,
    });
  }),

  http.put('/api/owner/menu', async ({ request }) => {
    const body = await request.json() as MenuUpdateRequest;

    const newItem: MenuItem = {
      id: `menu-${Date.now()}`,
      business_id: MOCK_BUSINESS_ID,
      name: body.name,
      aliases: {
        en: body.aliases || [],
        hi: [],
        bn: [],
        hinglish: [],
        benglish: [],
      },
      category: (body.category as 'bakery' | 'kitchen') || 'general',
      variants: {},
      unit: (body.unit as 'piece' | 'kg' | 'plate') || 'piece',
      prep_minutes: body.prep_minutes || 30,
      available: body.available ?? true,
      price: body.price_optional ?? undefined,
    };

    MOCK_MENU.push(newItem);

    return HttpResponse.json(newItem);
  }),

  // Settings
  http.get('/api/owner/settings', ({ request }) => {
    const url = new URL(request.url);
    const business_id = url.searchParams.get('business_id');

    return HttpResponse.json<BusinessSettings>({
      business_id: business_id || MOCK_BUSINESS_ID,
      name: 'Hindusthan Sweet & Biryani House',
      type: 'kitchen',
      config: { prep_buffer_minutes: 5, delivery_buffer_minutes: 10 },
      auto_send: { confirm_delivery_20min: true, ready_pickup: false },
      timezone: 'Asia/Kolkata',
    });
  }),

  http.put('/api/owner/settings', async ({ request }) => {
    const body = await request.json() as SettingsUpdateRequest;

    return HttpResponse.json<BusinessSettings>({
      business_id: MOCK_BUSINESS_ID,
      name: 'Hindusthan Sweet & Biryani House',
      type: 'kitchen',
      config: { prep_buffer_minutes: 5, delivery_buffer_minutes: 10 },
      auto_send: body.auto_send_json ? JSON.parse(body.auto_send_json) : { confirm_delivery_20min: true, ready_pickup: false },
      timezone: body.tz || 'Asia/Kolkata',
    });
  }),

  http.get('/api/owner/owner-settings', () => {
    return HttpResponse.json<OwnerSettings>({
      language_hints: ['hi-IN', 'bn-IN'],
      passcode_set: true,
    });
  }),

  // Customer Audio
  http.post('/api/customer/audio', async ({ request }) => {
    const formData = await request.formData();
    if (!formData.has('file')) {
      return HttpResponse.json({ error: 'Audio file is required' }, { status: 400 });
    }

    await new Promise(r => setTimeout(r, 500));

    return HttpResponse.json<CustomerDialogueResponse>({
      reply_text: 'I understood you want 2 kochuri and 2 mishti doi. Is that correct?',
      reply_audio_base64: null,
      lang: 'benglish',
      order_id: Date.now(),
      state: 'AWAITING_OWNER',
      summary: null,
      missing_slot: null,
      clarification_count: 0,
    });
  }),

  // Customer Text
  http.post('/api/customer/text', async ({ request }) => {
    const body = await request.json() as CustomerTextRequest;

    await new Promise(r => setTimeout(r, 300));

    return HttpResponse.json<CustomerDialogueResponse>({
      reply_text: `I understood: ${body.text}. Is that correct?`,
      reply_audio_base64: null,
      lang: body.lang_pref || 'hinglish',
      order_id: Date.now(),
      state: 'AWAITING_OWNER',
      summary: null,
      missing_slot: null,
      clarification_count: 0,
    });
  }),

  // Owner Audio
  http.post('/api/owner/audio', async ({ request }) => {
    const formData = await request.formData();
    if (!formData.has('file')) {
      return HttpResponse.json({ error: 'Audio file is required' }, { status: 400 });
    }

    await new Promise(r => setTimeout(r, 500));

    return HttpResponse.json<OwnerCommandResponse>({
      reply_text: 'Haan ji, 20 minute mein jayega, 365 UPI kar dena.',
      reply_audio_base64: null,
      intent: 'accept',
      order_id: 8938,
      outbox_id: Date.now(),
      state: 'CONFIRMED',
    });
  }),

  // Owner Text
  http.post('/api/owner/text', async ({ request }) => {
    const body = await request.json() as OwnerTextRequest;

    await new Promise(r => setTimeout(r, 300));

    return HttpResponse.json<OwnerCommandResponse>({
      reply_text: body.text,
      reply_audio_base64: null,
      intent: 'accept',
      order_id: 8938,
      outbox_id: Date.now(),
      state: 'CONFIRMED',
    });
  }),

  // Simulator Send
  http.post('/api/simulator/send', async ({ request }) => {
    const body = await request.json() as { text: string; business_id?: number; customer_id?: number; lang_pref?: string; provider_msg_id?: string };

    const newOrder: OrderSummary = {
      id: `ORD-${Date.now()}`,
      business_id: String(body.business_id || 1),
      customer_id: `cust-${Date.now()}`,
      channel: 'SIMULATOR',
      status: 'AWAITING_OWNER',
      items: [
        { id: `item-${Date.now()}`, menu_item_id: 'menu-003', name: 'Koraishutir Kochuri (4 Pcs) + Aloor Dom', quantity: 2, unit_price: 90 },
      ],
      mode: 'delivery',
      address_text: 'Simulated address',
      requested_at: new Date().toISOString(),
      delivery_eta_minutes: 20,
      language: (body.lang_pref as LanguageCode) || 'hinglish',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    MOCK_ORDERS.unshift(newOrder);

    return HttpResponse.json({ order: newOrder });
  }),

  // Tracker (not in OpenAPI - keep MSW)
  http.get('/api/track/:token', ({ params }) => {
    const orderId = params.token as string;
    const order = getOrderById(orderId);
    if (!order) {
      return HttpResponse.json({ error: 'Invalid tracking link' }, { status: 404 });
    }

    const messages = MOCK_MESSAGES.filter(m => m.order_id === orderId);

    const timeline: TrackTimelineEvent[] = [
      { status: 'AWAITING_OWNER', timestamp: order.requested_at, actor: 'customer', note: 'Order placed' },
    ];
    if (order.confirmed_at) {
      timeline.push({ status: 'CONFIRMED', timestamp: order.confirmed_at, actor: 'owner', note: 'Kitchen confirmed' });
    }
    if (order.preparing_at) {
      timeline.push({ status: 'PREPARING', timestamp: order.preparing_at, actor: 'owner', note: 'Kitchen started preparing' });
    }
    if (order.ready_at) {
      timeline.push({ status: 'READY', timestamp: order.ready_at, actor: 'owner', note: 'Order ready' });
    }
    if (order.out_for_delivery_at) {
      timeline.push({ status: 'OUT_FOR_DELIVERY', timestamp: order.out_for_delivery_at, actor: 'owner', note: 'Out for delivery' });
    }
    if (order.delivered_at) {
      timeline.push({ status: 'COMPLETED', timestamp: order.delivered_at, actor: 'owner', note: 'Delivered' });
    }

    return HttpResponse.json<TrackResponse>({
      order,
      messages,
      timeline,
      eta_minutes: order.delivery_eta_minutes,
      rider_name: order.rider_name || undefined,
      can_reply: ['AWAITING_OWNER', 'CONFIRMED', 'PREPARING', 'ALMOST_READY'].includes(order.status),
      reply_expires_at: new Date(Date.now() + 30 * 60 * 1000).toISOString(),
    });
  }),

  // Eval
  http.get('/api/eval/latest', () => {
    return HttpResponse.json<EvalLatestResponse>({
      run_id: 'eval-001',
      started_at: '2026-11-08T00:00:00Z',
      git_sha: 'abc123',
      results: MOCK_EVAL,
    });
  }),

  // Reminders
  http.post('/api/reminders/tick', () => {
    return HttpResponse.json({ success: true });
  }),
];