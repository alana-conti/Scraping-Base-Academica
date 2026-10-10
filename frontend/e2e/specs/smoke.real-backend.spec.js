import { test, expect } from '@playwright/test';

// Smoke com backend REAL (projeto `smoke`, sem mocks).
// Requer: backend em VITE_API_URL (default http://localhost:8001) com DB seedado,
// e frontend servido pelo webServer do Playwright.
// Roda com: npm run test:e2e:smoke  (ou make test-e2e-smoke)
// NÃO mocka nada aqui — se o backend não estiver no ar, este spec falha.
test.describe('Smoke backend real', () => {
  test('dashboard carrega do backend e navega até referências', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByTestId('navbar')).toBeVisible();
    await expect(page.getByTestId('stats-card')).toBeVisible({ timeout: 30 * 1000 });
    await page.getByTestId('nav-link-referencias').click();
    await expect(page).toHaveURL(/\/referencias/);
    await expect(page.getByTestId('citations-list')).toBeVisible({ timeout: 30 * 1000 });
  });
});
