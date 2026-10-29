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
  test('Top N de palavras-chave (geral) só fatia os dados, sem refetch nem recarregar a tela', async ({ page }) => {
    const keywords = Array.from({ length: 500 }, (_, i) => ({ palavra: `kw-${i + 1}`, frequencia: 1000 - i }));
    // Conta só a carga da seção geral (limit=500); outras seções e o StrictMode geram chamadas extras
    let generalRequests = 0;
    let otherKeywordRequests = 0;

    await page.route(
      (url) => url.pathname.startsWith('/analytics/keywords'),
      (route) => {
        const { pathname, searchParams } = new URL(route.request().url());
        if (pathname === '/analytics/keywords') {
          if (searchParams.get('limit') === '500') generalRequests += 1;
          else otherKeywordRequests += 1;
          return route.fulfill({ json: { keywords, total: keywords.length } });
        }
        otherKeywordRequests += 1;
        return route.fulfill({ json: [] });
      }
    );

    await page.goto('/analises');
    await page.getByTestId('aspect-palavras_chave').click();

    const rows = page.getByTestId('keywords-general-row');
    await expect(rows).toHaveCount(50);
    expect(generalRequests).toBeGreaterThan(0);
    const generalBefore = generalRequests;
    const otherBefore = otherKeywordRequests;

    // Marca o DOM: se a seção for desmontada/remontada, a marca some
    const heading = page.getByRole('heading', { name: 'Frequência de Palavras-Chave (Geral)' });
    await heading.evaluate((el) => { el.dataset.e2eMark = '1'; });

    await page.getByTestId('keywords-general-limit').selectOption('10');
    await expect(rows).toHaveCount(10);
    await expect(rows.first()).toContainText('kw-1');
    await page.getByTestId('keywords-general-limit').selectOption('200');
    await expect(rows).toHaveCount(200);

    await expect(heading).toHaveAttribute('data-e2e-mark', '1');
    expect(generalRequests).toBe(generalBefore);
    expect(otherKeywordRequests).toBe(otherBefore);
  });
});
