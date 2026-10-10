import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';

test.describe('Auth (NavBar + AuthModal)', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test('abre modal, faz login e exibe menu do usuário', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('auth-open-button').click();
    await expect(page.getByTestId('auth-modal')).toBeVisible();
    await page.getByTestId('auth-username-input').fill('leitor');
    await page.getByTestId('auth-password-input').fill('senha123');
    await page.getByTestId('auth-submit-button').click();
    await expect(page.getByTestId('user-menu-button')).toBeVisible();
  });

  test('login inválido exibe erro', async ({ page }) => {
    await page.route('**/token', (r) =>
      r.fulfill({ status: 401, json: { detail: 'Credenciais inválidas' } })
    );
    await page.goto('/');
    await page.getByTestId('auth-open-button').click();
    await page.getByTestId('auth-username-input').fill('invalido');
    await page.getByTestId('auth-password-input').fill('errada');
    await page.getByTestId('auth-submit-button').click();
    await expect(page.getByTestId('auth-error')).toBeVisible();
  });

  test('logout volta a exibir Entrar/Cadastrar', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('auth-open-button').click();
    await page.getByTestId('auth-username-input').fill('leitor');
    await page.getByTestId('auth-password-input').fill('senha123');
    await page.getByTestId('auth-submit-button').click();
    await expect(page.getByTestId('user-menu-button')).toBeVisible();
    await page.getByTestId('user-menu-button').click();
    await page.getByTestId('logout-button').click();
    await expect(page.getByTestId('auth-open-button')).toBeVisible();
  });

  test('modo esqueci-senha alterna o formulário', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('auth-open-button').click();
    await page.getByTestId('auth-forgot-button').click();
    await expect(page.getByTestId('auth-submit-button')).toContainText('Enviar Código');
  });
});
