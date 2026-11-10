import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test.describe('Accessibility', () => {
  test('Owner Panel has no WCAG AA violations', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByText('Owner Panel')).toBeVisible();

    const results = await new AxeBuilder({ page })
      .withTags(['wcag2aa', 'wcag21aa'])
      .analyze();

    expect(results.violations).toEqual([]);
  });

  test('Customer Tracker has no WCAG AA violations', async ({ page, request }) => {
    const apiBase = process.env.VITE_API_BASE_URL || 'http://localhost:8000';

    // Create a real order
    const response1 = await request.post(`${apiBase}/api/customer/text`, {
      data: {
        text: 'I want 1 Chocolate Cake for tomorrow 5pm pickup',
        business_id: 1,
        customer_id: 1,
        lang_pref: 'hinglish',
      },
    });

    expect(response1.ok()).toBeTruthy();
    await response1.json();

    const response2 = await request.post(`${apiBase}/api/customer/text`, {
      data: {
        text: 'yes',
        business_id: 1,
        customer_id: 1,
        lang_pref: 'hinglish',
      },
    });

    expect(response2.ok()).toBeTruthy();
    const data2 = await response2.json();

    let trackingToken = data2.tracking_token;

    if (!trackingToken && data2.order_id) {
      const orderResponse = await request.get(`${apiBase}/api/owner/orders/${data2.order_id}`);
      const orderData = await orderResponse.json();
      trackingToken = orderData.tracking_token;
    }

    test.skip(!trackingToken, 'Tracking token not available from API - backend does not expose it yet');

    await page.goto(`/track/${trackingToken}`);
    await expect(page.getByText('Order Tracker')).toBeVisible();

    const results = await new AxeBuilder({ page })
      .withTags(['wcag2aa', 'wcag21aa'])
      .analyze();

    expect(results.violations).toEqual([]);
  });
});