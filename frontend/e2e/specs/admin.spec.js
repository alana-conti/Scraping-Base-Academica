import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';
import { loginAs, ADMIN_USER, READER_USER } from '../helpers/auth.js';

// Admin é SÓ UI mockada: nenhum job real (OpenAI/scraping) é executado.
test.describe('Admin (/admin — UI mockada)', () => {
  test('não-admin vê Acesso Negado', async ({ page }) => {
    await loginAs(page, READER_USER);
    await mockApi(page);
    await page.goto('/admin');
    await expect(page.getByTestId('access-denied')).toBeVisible();
  });

  test('admin vê painel, status do lote e abas', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.goto('/admin');
    await expect(page.getByTestId('admin-page')).toBeVisible();
    await expect(page.getByText('Painel de Controle do Sistema')).toBeVisible();
    await expect(page.getByTestId('tab-embeddings')).toBeVisible();
    await expect(page.getByTestId('tab-referencias')).toBeVisible();
    await expect(page.getByTestId('tab-conflitos')).toBeVisible();
  });

  test('enviar lote de embeddings chama batch/start (mock)', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.route('**/admin/embeddings/batch/start*', (r) =>
      r.fulfill({ json: { status: 'success', message: 'Lote iniciado (mock)', batch_id: 'batch_e2e_001', count: 2 } })
    );
    await page.goto('/admin');
    // handleStartBatch usa window.confirm — aceitar o diálogo (padrão E2E, ver docs/dev/E2E_TESTS.md)
    page.on('dialog', (d) => d.accept());
    await page.getByTestId('admin-batch-start').click();
    await expect(page.getByText(/Lote iniciado/)).toBeVisible();
  });

  test('aba Conflitos lista pendências mockadas', async ({ page }) => {
    await loginAs(page, ADMIN_USER);
    await mockApi(page);
    await page.goto('/admin');
    await page.getByTestId('tab-conflitos').click();
    await expect(page.getByText('Pedagogia do oprimido')).toBeVisible();
  });
});
