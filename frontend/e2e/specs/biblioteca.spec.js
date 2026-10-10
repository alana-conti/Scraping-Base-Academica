import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';
import { loginAs, READER_USER } from '../helpers/auth.js';

test.describe('Biblioteca (/biblioteca)', () => {
  test('sem login redireciona para /', async ({ page }) => {
    await mockApi(page);
    await page.goto('/biblioteca');
    await expect(page).toHaveURL(/\/$/);
  });

  test('com login lista salvos e remove um item', async ({ page }) => {
    await loginAs(page, READER_USER);
    await mockApi(page);
    await page.goto('/biblioteca');
    await expect(page.getByTestId('biblioteca-pubs')).toBeVisible();
    await expect(page.getByTestId('saved-pub-row')).toHaveCount(1);
    await page.getByTestId('saved-pub-remove').first().click();
    await expect(page.getByTestId('biblioteca-empty')).toBeVisible();
  });

  test('troca para aba de análises salvas', async ({ page }) => {
    await loginAs(page, READER_USER);
    await mockApi(page);
    await page.goto('/biblioteca');
    await page.getByTestId('biblioteca-tab-analises').click();
    await expect(page.getByText('Análise mobilidade')).toBeVisible();
  });
});
