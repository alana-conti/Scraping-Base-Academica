import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';

test.describe('Vetorização (/vetorizacao)', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test('exibe total processado e tabela comparativa', async ({ page }) => {
    await page.goto('/vetorizacao');
    await expect(page.getByTestId('vet-total')).toContainText('2');
    await expect(page.getByTestId('vet-table')).toBeVisible();
    await expect(page.getByTestId('vet-row')).toHaveCount(2);
  });

  test('troca de dataset refaz request', async ({ page }) => {
    const req = page.waitForRequest((r) => r.url().includes('/analytics/vectorization') && r.url().includes('reduzido'));
    await page.goto('/vetorizacao');
    await page.getByTestId('vet-dataset-reduzido').click();
    await req;
  });

  test('toggle "Por que usar IA?" exibe explicação', async ({ page }) => {
    await page.goto('/vetorizacao');
    await page.getByTestId('vet-importance-toggle').click();
    await expect(page.getByText('Embeddings de IA')).toBeVisible();
  });
});
