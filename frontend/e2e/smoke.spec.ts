import { test, expect } from '@playwright/test';

test('has title and renders panels', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle(/Order Desk/);
  await expect(page.locator('h1')).toContainText('Order Desk');
  await expect(page.getByText('Owner Panel')).toBeVisible();
  await expect(page.getByText('Customer Tracker')).toBeVisible();
});

