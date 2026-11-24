// Mock central da API — importa UM fixture por endpoint.
// Padrão: specs chamam `mockApi(page)` e sobrescrevem o que for específico do teste.
// Nunca mockar navegação/roteamento; só `**`-paths da API (axios usa VITE_API_URL).
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const fx = (name) => JSON.parse(readFileSync(join(here, '..', 'fixtures', name), 'utf8'));

const F = {
  stats: () => fx('stats.json'),
  universities: () => fx('universities.json'),
  publications: () => fx('publications.json'),
  semantic: () => fx('semantic.json'),
  savedPublications: () => fx('saved-publications.json'),
  savedAnalyses: () => fx('saved-analyses.json'),
  vectorization: () => fx('vectorization.json'),
  citationsSummary: () => fx('citations-summary.json'),
  citationsList: () => fx('citations-list.json'),
  tracking: () => fx('tracking.json'),
  ppgTypes: () => fx('ppg-types.json'),
  popularSearches: () => fx('popular-searches.json'),
  popularPublications: () => fx('popular-publications.json'),
  usageTimeseries: () => fx('usage-timeseries.json'),
  zeroResultSearches: () => fx('zero-result-searches.json'),
  engagement: () => fx('engagement.json'),
  searchInsights: () => fx('search-insights.json'),
  collectionInterest: () => fx('collection-interest.json'),
  batchStatus: () => fx('batch-status.json'),
  batchJobs: () => fx('batch-jobs.json'),
  conflicts: () => fx('conflicts.json'),
  authors: () => fx('authors.json'),
};

export async function mockApi(page, overrides = {}) {
  const get = (key, fallback) => (overrides[key] !== undefined ? overrides[key] : fallback());

  await page.route('**/stats', (r) => r.fulfill({ json: get('stats', F.stats) }));
  await page.route('**/universities/', (r) => r.fulfill({ json: get('universities', F.universities) }));
  await page.route('**/publications/?*', (r) => r.fulfill({ json: get('publications', F.publications) }));
  await page.route('**/search/semantic*', (r) => r.fulfill({ json: get('semantic', F.semantic) }));
  await page.route('**/analytics/tracking', (r) => r.fulfill({ json: get('tracking', F.tracking) }));
  await page.route('**/analytics/ppg-types', (r) => r.fulfill({ json: get('ppgTypes', F.ppgTypes) }));
  await page.route('**/analytics/vectorization*', (r) => r.fulfill({ json: get('vectorization', F.vectorization) }));
  await page.route('**/api/citations/analytics/summary*', (r) => r.fulfill({ json: get('citationsSummary', F.citationsSummary) }));
  await page.route('**/api/citations/list*', (r) => r.fulfill({ json: get('citationsList', F.citationsList) }));
  await page.route('**/users/me/saved-publications', (r) =>
    r.request().method() === 'GET'
      ? r.fulfill({ json: get('savedPublications', F.savedPublications) })
      : r.fulfill({ json: { status: 'success' } })
  );
  await page.route('**/users/me/saved-publications/*', (r) => r.fulfill({ json: { status: 'success' } }));
  await page.route('**/users/me/saved-analyses', (r) =>
    r.request().method() === 'GET'
      ? r.fulfill({ json: get('savedAnalyses', F.savedAnalyses) })
      : r.fulfill({ json: { status: 'success' } })
  );
  await page.route('**/users/me/saved-analyses/*', (r) => r.fulfill({ json: { status: 'success' } }));
  await page.route('**/analytics/popular-searches', (r) => r.fulfill({ json: get('popularSearches', F.popularSearches) }));
  await page.route('**/analytics/popular-publications', (r) => r.fulfill({ json: get('popularPublications', F.popularPublications) }));
  await page.route('**/analytics/usage-timeseries*', (r) => r.fulfill({ json: get('usageTimeseries', F.usageTimeseries) }));
  await page.route('**/analytics/zero-result-searches*', (r) => r.fulfill({ json: get('zeroResultSearches', F.zeroResultSearches) }));
  await page.route('**/analytics/engagement*', (r) => r.fulfill({ json: get('engagement', F.engagement) }));
  await page.route('**/analytics/search-insights*', (r) => r.fulfill({ json: get('searchInsights', F.searchInsights) }));
  await page.route('**/analytics/collection-interest*', (r) => r.fulfill({ json: get('collectionInterest', F.collectionInterest) }));
  await page.route('**/users', (r) =>
    r.request().method() === 'GET' ? r.fulfill({ json: get('users', () => fx('users.json')) }) : r.fulfill({ json: { status: 'success' } })
  );
  await page.route('**/users/*', (r) => r.fulfill({ json: { status: 'success' } }));
  await page.route('**/admin/embeddings/batch/status', (r) => r.fulfill({ json: get('batchStatus', F.batchStatus) }));
  await page.route('**/api/batch-jobs*', (r) => r.fulfill({ json: get('batchJobs', F.batchJobs) }));
  await page.route('**/api/citations/pending-conflicts*', (r) => r.fulfill({ json: get('conflicts', F.conflicts) }));
  await page.route('**/api/citations/authors*', (r) => r.fulfill({ json: get('authors', F.authors) }));

  // POSTs de admin/job — só UI mockada (sem OpenAI/scraping reais)
  for (const path of [
    '**/token',
    '**/register',
    '**/auth/forgot-password',
    '**/auth/reset-password',
    '**/scrape',
    '**/admin/scraping/run',
    '**/admin/embeddings/batch/start*',
    '**/admin/embeddings/batch/collect*',
    '**/admin/embeddings/batch/process-analytics*',
    '**/api/citations/extract-pagedetect*',
    '**/api/citations/collect-citation-detection*',
    '**/api/citations/extract-parsing*',
    '**/api/citations/collect-parsing*',
    '**/api/citations/resolve-conflict*',
    '**/api/citations/authors/merge',
    '**/api/batch-jobs/check-status*',
    '**/analytics/log-search*',
    '**/analytics/event',
  ]) {
    await page.route(path, (r) => {
      if (path === '**/token') {
        return r.fulfill({
          json: {
            access_token: 'e2e-token',
            user: { id: 2, username: 'leitor', email: 'leitor@test.com', role: 'leitor' },
          },
        });
      }
      return r.fulfill({ json: { status: 'success', message: 'ok (mock E2E)', batch_id: 'batch_e2e_001', count: 2 } });
    });
  }
}
