import { expect, test } from '@playwright/test';
test('workspace loads in a browser', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'ANDAAZ' })).toBeVisible();
  await expect(page.getByText(/not configured/)).toBeVisible();
});
