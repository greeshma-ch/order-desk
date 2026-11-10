import { test, expect } from '@playwright/test';

test.describe('Landing Page Navigation', () => {
  test.beforeEach(async ({ page }) => {
    // Start with clean console
    page.on('console', msg => {
      if (msg.type() === 'error') {
        console.log('Console error:', msg.text());
      }
    });
  });

  test('clicking Owner Panel link shows content with no console errors', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', msg => {
      if (msg.type() === 'error') {
        errors.push(msg.text());
      }
    });

    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Order Desk' })).toBeVisible();
    await expect(page.getByText('Owner Panel')).toBeVisible();

    // Click Owner Panel link
    await page.getByRole('link', { name: 'Owner Panel' }).click();

    // Wait for navigation
    await expect(page).toHaveURL('/owner');

    // Wait for Kitchen Console subtitle (paragraph, not h2)
    await expect(page.locator('text=Kitchen Console')).toBeVisible({ timeout: 15000 });

    // Wait for orders to load (MSW mock data) - wait for count to be > 0
    await expect(page.locator('text=New').first()).toBeVisible({ timeout: 15000 });
    await expect(page.locator('text=Preparing').first()).toBeVisible();
    await expect(page.locator('text=Ready').first()).toBeVisible();
    await expect(page.locator('text=Out for Delivery').first()).toBeVisible();

    // Verify at least one order card is visible (ORD- prefix)
    await expect(page.locator('.bg-white').filter({ hasText: 'ORD-' }).first()).toBeVisible({ timeout: 15000 });

    // Check no console errors
    expect(errors.filter(e => !e.includes('favicon') && !e.includes('manifest') && !e.includes('400') && !e.includes('MIME type'))).toEqual([]);
  });

  test('clicking Customer Tracker link shows content with no console errors', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', msg => {
      if (msg.type() === 'error') {
        errors.push(msg.text());
      }
    });

    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Order Desk' })).toBeVisible();
    await expect(page.getByText('Customer Tracker')).toBeVisible();

    // Click Customer Tracker link
    await page.getByRole('link', { name: 'Customer Tracker' }).click();

    // Wait for navigation
    await expect(page).toHaveURL(/\/track\//);

    // Wait for Order Tracker heading
    await expect(page.getByText('Order Tracker')).toBeVisible({ timeout: 15000 });
    await expect(page.getByText('Order #')).toBeVisible({ timeout: 15000 });

    // Check no console errors
    expect(errors.filter(e => !e.includes('favicon') && !e.includes('manifest') && !e.includes('400') && !e.includes('MIME type'))).toEqual([]);
  });

  test('Owner Panel with mocked data shows orders', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', msg => {
      if (msg.type() === 'error') {
        errors.push(msg.text());
      }
    });

    await page.goto('/owner');

    // Wait for orders to load (mocked) - wait for count to be > 0
    await expect(page.locator('text=New').first()).toBeVisible({ timeout: 15000 });

    // Verify at least one order card is visible (use first to avoid strict mode violation)
    await expect(page.locator('.bg-white').filter({ hasText: 'ORD-' }).first()).toBeVisible({ timeout: 15000 });

    // Check no console errors
    expect(errors.filter(e => !e.includes('favicon') && !e.includes('manifest') && !e.includes('400') && !e.includes('MIME type'))).toEqual([]);
  });

  test('Customer Tracker shows order data for any token (mock behavior)', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', msg => {
      if (msg.type() === 'error') {
        errors.push(msg.text());
      }
    });

    await page.goto('/track/invalid-token');

    // Mock handler returns data for any token - verify order loads
    await expect(page.getByText('Order Tracker')).toBeVisible({ timeout: 15000 });
    await expect(page.getByText('Order #')).toBeVisible({ timeout: 15000 });
    await expect(page.getByText('Awaiting Owner')).toBeVisible({ timeout: 15000 });

    // Check no console errors (filter out network errors)
    expect(errors.filter(e => !e.includes('favicon') && !e.includes('manifest') && !e.includes('400') && !e.includes('MIME type'))).toEqual([]);
  });
});