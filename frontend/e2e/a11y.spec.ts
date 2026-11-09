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

  test('Customer Tracker has no WCAG AA violations', async ({ page }) => {
    await page.goto('/track/test-token-123');
    await expect(page.getByText('Order Tracker')).toBeVisible();

    const results = await new AxeBuilder({ page })
      .withTags(['wcag2aa', 'wcag21aa'])
      .analyze();

    expect(results.violations).toEqual([]);
  });
});