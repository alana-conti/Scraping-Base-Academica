import { test, expect } from '@playwright/test';
import { mockApi } from '../helpers/mocks.js';
import { loginAs, READER_USER } from '../helpers/auth.js';

// Eventos do Umami. Sem VITE_UMAMI_WEBSITE_ID o script real não carrega, então
// um stub de window.umami captura as chamadas — nada sai para a rede.
const stubUmami = (page) =>
  page.addInitScript(() => {
    window.__umamiEvents = [];
    window.umami = { track: (name, data) => window.__umamiEvents.push({ name, data }) };
  });

const events = (page) => page.evaluate(() => window.__umamiEvents);
const eventNamed = async (page, name) => (await events(page)).find((e) => e.name === name);

test.describe('Analytics (eventos Umami)', () => {
  test.beforeEach(async ({ page }) => {
    await stubUmami(page);
    await mockApi(page);
  });

  test('sem ID configurado não injeta o script do Umami', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByTestId('pub-table')).toBeVisible();
    await expect(page.locator('script[data-website-id]')).toHaveCount(0);
  });

  test('busca envia modo e se houve resultado, sem o termo', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByTestId('pub-table')).toBeVisible();
    await page.getByTestId('search-input').fill('mobilidade urbana');
    await page.getByTestId('search-input').press('Enter');
    await expect.poll(() => eventNamed(page, 'busca')).toBeTruthy();
    const ev = await eventNamed(page, 'busca');
    expect(ev.data).toEqual({ modo: 'keyword', com_resultado: true });
    expect(JSON.stringify(await events(page))).not.toContain('mobilidade');
  });

  test('busca semântica sem resultado', async ({ page }) => {
    await mockApi(page, { semantic: { data: [], total: 0 } });
    await page.goto('/');
    await page.getByTestId('search-mode-semantic').click();
    await page.getByTestId('search-input').fill('termo inexistente');
    await page.getByTestId('search-input').press('Enter');
    await expect.poll(() => eventNamed(page, 'busca')).toBeTruthy();
    expect((await eventNamed(page, 'busca')).data).toEqual({ modo: 'semantic', com_resultado: false });
  });

  test('login dispara evento login', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('auth-open-button').click();
    await page.getByTestId('auth-username-input').fill('leitor');
    await page.getByTestId('auth-password-input').fill('senha123');
    await page.getByTestId('auth-submit-button').click();
    await expect(page.getByTestId('user-menu-button')).toBeVisible();
    await expect.poll(() => eventNamed(page, 'login')).toBeTruthy();
  });

  test('abrir PDF dispara abrir_pdf com origem e registra view', async ({ page, context }) => {
    const pubs = await (await import('node:fs')).promises
      .readFile(new URL('../fixtures/publications.json', import.meta.url), 'utf8')
      .then(JSON.parse);
    pubs.data[0].link_pdf = 'https://repositorio.example.org/tese.pdf';
    await mockApi(page, { publications: pubs });
    await context.route('https://repositorio.example.org/**', (r) => r.fulfill({ body: 'pdf' }));
    const view = page.waitForRequest((r) => r.method() === 'POST' && /\/publications\/\d+\/view/.test(r.url()));
    await page.route('**/publications/*/view', (r) => r.fulfill({ json: { message: 'ok' } }));

    await page.goto('/');
    // O dropdown fecha em qualquer scroll; rola antes para o clique não disparar scroll
    const toggle = page.getByTestId('pdf-cell-toggle').first();
    await toggle.scrollIntoViewIfNeeded();
    await expect(async () => {
      await toggle.click();
      await expect(page.getByTestId('pdf-link-site')).toBeVisible({ timeout: 1000 });
    }).toPass();
    await page.getByTestId('pdf-link-site').click();
    await view;
    expect((await eventNamed(page, 'abrir_pdf')).data).toEqual({ origem: 'site' });
  });

  test('salvar publicação dispara salvar_publicacao', async ({ page }) => {
    await loginAs(page, READER_USER);
    await mockApi(page, { savedPublications: [] });
    await page.goto('/');
    await page.getByTestId('save-publication-button').first().click();
    await expect.poll(() => eventNamed(page, 'salvar_publicacao')).toBeTruthy();
  });
});
