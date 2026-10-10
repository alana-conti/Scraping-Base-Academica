/* eslint-env node */
// Playwright E2E — estratégia híbrida (ver docs/E2E_TESTS.md).
// Maioria dos specs usa API mockada via page.route (helpers/mocks.js).
// Só smoke.real-backend.spec.js fala com backend real (projeto `smoke`).
import { defineConfig, devices } from '@playwright/test';

const __dirname = import.meta.dirname;

const FRONTEND_PORT = Number(process.env.FRONTEND_PORT || 5173);
const BACKEND_PORT = Number(process.env.BACKEND_PORT || 8001);
const BASE_URL = process.env.PLAYWRIGHT_BASE_URL || `http://localhost:${FRONTEND_PORT}`;
const API_URL = process.env.VITE_API_URL || `http://localhost:${BACKEND_PORT}`;

export default defineConfig({
  testDir: './e2e/specs',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 2 : undefined,
  reporter: [['list'], ['html', { open: 'never' }]],
  timeout: 60 * 1000,
  expect: { timeout: 10 * 1000 },
  use: {
    baseURL: BASE_URL,
    trace: 'retain-on-failure',
    video: 'retain-on-failure',
    screenshot: 'only-on-failure',
    extraHTTPHeaders: {},
  },
  projects: [
    {
      name: 'e2e',
      use: { ...devices['Desktop Chrome'] },
      testIgnore: /smoke\.real-backend\.spec\.js/,
    },
    {
      name: 'smoke',
      use: { ...devices['Desktop Chrome'] },
      testMatch: /smoke\.real-backend\.spec\.js/,
    },
  ],
  webServer: process.env.PLAYWRIGHT_NO_SERVER
    ? undefined
    : [
        {
          command: `npm run dev -- --port ${FRONTEND_PORT} --strictPort`,
          cwd: __dirname,
          port: FRONTEND_PORT,
          reuseExistingServer: !process.env.CI,
          timeout: 120 * 1000,
          env: { ...process.env, VITE_API_URL: API_URL },
        },
      ],
});
