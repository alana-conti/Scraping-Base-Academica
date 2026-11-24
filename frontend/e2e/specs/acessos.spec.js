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
});
