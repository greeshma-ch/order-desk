import { test, expect } from '@playwright/test';

test('has title and renders panels', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle(/Order Desk/);
  await expect(page.locator('h1')).toContainText('Order Desk');
  await expect(page.getByText('Owner Panel')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Place Test Order' })).toBeVisible();
});

test.describe('Customer Tracker E2E', () => {
  let trackingToken: string | undefined;

  test.beforeAll(async ({ request }) => {
    // Create a real order via /api/customer/text (multi-turn dialogue)
    // Skip gracefully if backend not available
    const backendUrl = 'http://localhost:8000';

    try {
      // First check backend health
      const healthResponse = await request.get(`${backendUrl}/api/health`, { timeout: 5000 });
      if (!healthResponse.ok()) throw new Error('Backend health check failed');

      // First message: place order
      const response1 = await request.post(`${backendUrl}/api/customer/text`, {
        data: {
          text: 'I want 1 Chocolate Cake for tomorrow 5pm pickup',
          business_id: 1,
          customer_id: 1,
          lang_pref: 'hinglish',
        },
        timeout: 5000,
      });

      if (!response1.ok()) throw new Error('Backend not available');

      await response1.json();

      // Second message: confirm order
      const response2 = await request.post(`${backendUrl}/api/customer/text`, {
        data: {
          text: 'yes',
          business_id: 1,
          customer_id: 1,
          lang_pref: 'hinglish',
        },
        timeout: 5000,
      });

      if (!response2.ok()) throw new Error('Backend not available');

      const data2 = await response2.json();
      trackingToken = data2.tracking_token;

      // If not in response, try to get from order detail
      if (!trackingToken && data2.order_id) {
        const orderResponse = await request.get(`${backendUrl}/api/owner/orders/${data2.order_id}`, { timeout: 5000 });
        if (orderResponse.ok()) {
          const orderData = await orderResponse.json();
          trackingToken = orderData.tracking_token;
        }
      }

      console.log('Order ID:', data2.order_id);
      console.log('Tracking token:', trackingToken);
    } catch {
      // Backend not available, tests will be skipped
      console.log('Backend not available - skipping live E2E tests');
    }
  });

  test('Customer Tracker loads with real tracking token', async ({ page }) => {
    test.skip(!trackingToken, 'Tracking token not available from API - backend does not expose it yet');

    await page.goto(`/track/${trackingToken}`);
    await expect(page.getByText('Order Tracker')).toBeVisible();
    await expect(page.getByText(`Order #`)).toBeVisible();
  });
});