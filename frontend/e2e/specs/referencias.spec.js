import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';

test.describe('Referências (/referencias)', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test('exibe total de trabalhos analisados e lista rastreável', async ({ page }) => {
    await page.goto('/referencias');
    await expect(page.getByTestId('ref-total')).toContainText('42');
    await expect(page.getByTestId('citations-list')).toBeVisible();
    await expect(page.getByTestId('citation-row')).toHaveCount(2);
    await expect(page.getByText('Mobilidade urbana sustentável em Santa Catarina')).toBeVisible();
  });

  test('filtro por autor refaz request da lista', async ({ page }) => {
    const req = page.waitForRequest((r) => r.url().includes('/api/citations/list') && r.url().includes('FREIRE'));
    await page.goto('/referencias');
    await page.getByTestId('citations-filter-author').fill('FREIRE');
    await page.getByTestId('citations-search-button').click();
    await req;
  });
});
