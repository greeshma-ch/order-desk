import { test, expect } from '@playwright/test';

const widths = [1920, 1366, 390];

test.describe('Screenshots', () => {
  for (const width of widths) {
    test(`Owner Board at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 1080 });
      await page.goto('/owner', { waitUntil: 'networkidle' });
      await page.waitForTimeout(1000);
      await expect(page).toHaveScreenshot(`owner-board-${width}px.png`, { fullPage: true });
    });

    test(`Customer Tracker at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 1080 });
      await page.goto('/track/test-token-123', { waitUntil: 'networkidle' });
      await page.waitForTimeout(1000);
      await expect(page).toHaveScreenshot(`customer-tracker-${width}px.png`, { fullPage: true });
    });
  }
});
