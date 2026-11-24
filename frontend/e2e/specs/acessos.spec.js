import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';
import { loginAs, ADMIN_USER, READER_USER } from '../helpers/auth.js';

test.describe('Acessos (/acessos — admin)', () => {
  test('não-admin vê Acesso Negado', async ({ page }) => {
    await loginAs(page, READER_USER);
    await mockApi(page);
    await page.goto('/acessos');
    await expect(page.getByTestId('access-denied')).toBeVisible();
  });

  test('admin lista usuários e abre modal de edição', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.goto('/acessos');
    await expect(page.getByTestId('acessos-page')).toBeVisible();
    await expect(page.getByTestId('user-row')).toHaveCount(2);
    await page.getByTestId('user-edit-button').first().click();
    await expect(page.getByTestId('edit-user-modal')).toBeVisible();
  });

  test('admin altera perfil e salva (PUT /users/:id)', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    const put = page.waitForRequest((r) => r.method() === 'PUT' && /\/users\/\d+/.test(r.url()));
    await page.goto('/acessos');
    await page.getByTestId('user-edit-button').first().click();
    await page.getByTestId('edit-user-role').selectOption('admin');
    await page.getByTestId('edit-user-modal').getByRole('button', { name: /salvar/i }).click();
    await put;
  });

  test('admin vê uso diário e troca o período (GET usage-timeseries?days=7)', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.goto('/acessos');
    await expect(page.getByTestId('usage-timeseries')).toBeVisible();
    await expect(page.getByTestId('usage-total-buscas')).toHaveText('60');
    const req = page.waitForRequest((r) => r.url().includes('/analytics/usage-timeseries') && r.url().includes('days=7'));
    await page.getByTestId('usage-period-7').click();
    await req;
  });

  test('admin vê buscas sem resultado', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.goto('/acessos');
    await expect(page.getByTestId('zero-result-row')).toHaveCount(2);
    await expect(page.getByTestId('zero-result-row').first()).toContainText('computação quântica');
    await expect(page.getByTestId('zero-result-row').first()).toContainText('3×');
  });

  test('sem buscas vazias mostra estado vazio', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page, { zeroResultSearches: [] });
    await page.goto('/acessos');
    await expect(page.getByTestId('zero-result-searches')).toContainText('Nenhuma busca sem resultado');
  });

  test('admin vê sessões, análises abertas e interesse no acervo', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.goto('/acessos');
    await expect(page.getByTestId('engagement-sessions')).toHaveText('40');
    await expect(page.getByTestId('engagement-anonymous')).toHaveText('75%');
    await expect(page.getByTestId('engagement-conversion')).toHaveText('25%');
    await expect(page.getByTestId('engagement-aspect-row')).toHaveCount(3);
    await expect(page.getByTestId('engagement-aspect-row').first()).toContainText('Temática');
    await expect(page.getByTestId('interest-university-row').first()).toContainText('FURB');
    await expect(page.getByTestId('interest-ppg-row')).toHaveCount(3);
    await expect(page.getByTestId('interest-ppg-row').first()).toContainText('Educação');
  });

  test('admin vê qualidade da busca (modo, tendência, perfil, filtros)', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.goto('/acessos');
    const modes = page.getByTestId('search-mode-row');
    await expect(modes.first()).toContainText('Simples');
    await expect(modes.first()).toContainText('10% sem resultado');
    await expect(page.getByTestId('trending-term-row').first()).toContainText('inteligência artificial');
    await expect(page.getByTestId('search-profile-row').first()).toContainText('Sem login');
    await expect(page.getByTestId('search-filter-row')).toContainText('universidade: FURB');
  });

  test('trocar período recarrega os painéis com o mesmo days', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.goto('/acessos');
    await expect(page.getByTestId('engagement-summary')).toBeVisible();
    const reqs = ['engagement', 'search-insights', 'collection-interest'].map((p) =>
      page.waitForRequest((r) => r.url().includes(`/analytics/${p}`) && r.url().includes('days=90'))
    );
    await page.getByTestId('usage-period-90').click();
    await Promise.all(reqs);
  });

  test('painéis vazios mostram estado vazio', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page, {
      engagement: { days: 30, sessions: 0, logged_sessions: 0, anonymous_sessions: 0, search_sessions: 0, search_to_pdf_sessions: 0, analyses: [], engines: [], datasets: [] },
      collectionInterest: { days: 30, universities: [], ppgs: [] },
    });
    await page.goto('/acessos');
    await expect(page.getByTestId('engagement-conversion')).toHaveText('0%');
    await expect(page.getByTestId('engagement-summary')).toContainText('Nenhuma análise aberta');
    await expect(page.getByTestId('collection-interest')).toContainText('Sem interações no período');
  });
});
