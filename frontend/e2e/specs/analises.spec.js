import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';

test.describe('Análises (/analises)', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test('carrega filtros globais e aspecto padrão', async ({ page }) => {
    await page.goto('/analises');
    await expect(page.getByTestId('global-filters')).toBeVisible();
    await expect(page.getByTestId('filter-university')).toBeVisible();
    await expect(page.getByTestId('analises-aspects')).toBeVisible();
  });

  test('troca de aspecto Temática exibe controles de motor/dataset', async ({ page }) => {
    await page.goto('/analises');
    await page.getByTestId('aspect-tematica').click();
    await expect(page.getByTestId('engine-ai')).toBeVisible();
    await expect(page.getByTestId('dataset-completo')).toBeVisible();
  });

  test('engine ai + pares volta para completo (sincronia)', async ({ page }) => {
    await page.goto('/analises');
    await page.getByTestId('aspect-tematica').click();
    await page.getByTestId('engine-tfidf').click();
    await expect(page.getByTestId('dataset-pares')).toBeVisible();
    await page.getByTestId('dataset-pares').click();
    await page.getByTestId('engine-ai').click();
    await expect(page.getByTestId('dataset-pares')).toHaveCount(0);
  });

  test('filtro por universidade atualiza PPGs', async ({ page }) => {
    await page.goto('/analises');
    await page.getByTestId('filter-university').selectOption('FURB');
    await expect(page.getByTestId('filter-ppg')).toBeVisible();
  });
});
