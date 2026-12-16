import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';

test.describe('Dashboard (/) — Publicações', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test('carrega stats, tabela e paginação', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByTestId('stats-card')).toBeVisible();
    await expect(page.getByTestId('stats-total')).toContainText('120');
    await expect(page.getByTestId('pub-table')).toBeVisible();
    await expect(page.getByTestId('pub-row')).toHaveCount(2);
    await expect(page.getByTestId('pagination-info')).toContainText('Página 1 de 3');
  });

  test('exibe marca Academic Base (título e logo)', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle('Academic Base');
    await expect(page.getByTestId('navbar-logo')).toBeVisible();
    await expect(page.getByTestId('navbar-logo')).toHaveAttribute('alt', 'Academic Base');
  });

  test('busca simples filtra e dispara request com search', async ({ page }) => {
    let lastUrl = '';
    await page.route('**/publications/?*', async (r) => {
      lastUrl = r.request().url();
      const { readFileSync } = await import('node:fs');
      const { dirname, join } = await import('node:path');
      const { fileURLToPath } = await import('node:url');
      const fx = join(dirname(fileURLToPath(import.meta.url)), '..', 'fixtures', 'publications.json');
      await r.fulfill({ json: JSON.parse(readFileSync(fx, 'utf8')) });
    });
    await page.goto('/');
    await expect(page.getByTestId('pub-table')).toBeVisible();
    await page.getByTestId('search-input').fill('mobilidade');
    await page.getByTestId('search-input').press('Enter');
    await expect.poll(() => lastUrl.includes('search=mobilidade')).toBe(true);
  });

  test('busca semântica chama /search/semantic', async ({ page }) => {
    const semantic = page.waitForResponse('**/search/semantic*');
    await page.goto('/');
    await page.getByTestId('search-mode-semantic').click();
    await page.getByTestId('search-input').fill('sustentabilidade urbana em SC');
    await page.getByTestId('search-input').press('Enter');
    const res = await semantic;
    expect(res.ok()).toBeTruthy();
    await expect(page.getByTestId('pub-table')).toBeVisible();
  });

  test('botão Enter dispara a busca simples sem usar o teclado', async ({ page }) => {
    let lastUrl = '';
    await page.route('**/publications/?*', async (r) => {
      lastUrl = r.request().url();
      const { readFileSync } = await import('node:fs');
      const { dirname, join } = await import('node:path');
      const { fileURLToPath } = await import('node:url');
      const fx = join(dirname(fileURLToPath(import.meta.url)), '..', 'fixtures', 'publications.json');
      await r.fulfill({ json: JSON.parse(readFileSync(fx, 'utf8')) });
    });
    await page.goto('/');
    await expect(page.getByTestId('pub-table')).toBeVisible();
    await expect(page.getByTestId('search-submit')).toBeVisible();
    await page.getByTestId('search-input').fill('mobilidade');
    await page.getByTestId('search-submit').click();
    await expect.poll(() => lastUrl.includes('search=mobilidade')).toBe(true);
  });

  test('botão Enter dispara a busca semântica', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('search-mode-semantic').click();
    await expect(page.getByTestId('search-submit')).toBeVisible();
    await page.getByTestId('search-input').fill('sustentabilidade urbana em SC');
    const semantic = page.waitForResponse('**/search/semantic*');
    await page.getByTestId('search-submit').click();
    const res = await semantic;
    expect(res.ok()).toBeTruthy();
    await expect(page.getByTestId('pub-table')).toBeVisible();
  });

  test('troca de aba Teses refaz request com type=Tese', async ({ page }) => {
    const req = page.waitForRequest((r) => r.url().includes('/publications/') && r.url().includes('Tese'));
    await page.goto('/');
    await page.getByTestId('tab-Tese').click();
    await req;
  });

  test('paginação avança para página 2', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByTestId('pub-table')).toBeVisible();
    await page.getByTestId('pagination-next').click();
    await expect(page.getByTestId('pagination-info')).toContainText('Página 2 de 3');
  });

  test('registra a busca após o resultado, com modo e nº de resultados', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByTestId('pub-table')).toBeVisible();
    const log = page.waitForRequest((r) => r.method() === 'POST' && r.url().includes('/analytics/log-search'));
    await page.getByTestId('search-input').fill('mobilidade');
    await page.getByTestId('search-input').press('Enter');
    const url = new URL((await log).url());
    expect(url.searchParams.get('query')).toBe('mobilidade');
    expect(url.searchParams.get('mode')).toBe('keyword');
    expect(url.searchParams.get('result_count')).toBe('120');
  });

  test('busca semântica registra modo semantic', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('search-mode-semantic').click();
    const log = page.waitForRequest((r) => r.method() === 'POST' && r.url().includes('/analytics/log-search'));
    await page.getByTestId('search-input').fill('sustentabilidade urbana');
    await page.getByTestId('search-input').press('Enter');
    const url = new URL((await log).url());
    expect(url.searchParams.get('mode')).toBe('semantic');
    expect(url.searchParams.get('result_count')).toBe('1');
  });
});
