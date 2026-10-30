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
  test.describe('Frequência de palavras-chave (geral)', () => {
    // 100 palavras: 10 contêm "Desenvolvimento", 1 tem acento ("Educação")
    const keywords = Array.from({ length: 100 }, (_, i) => ({
      palavra: i === 5 ? 'Educação' : i % 10 === 0 ? `Desenvolvimento ${i}` : `tema-${i}`,
      frequencia: 1000 - i,
    }));
    let fullListRequests;

    test.beforeEach(async ({ page }) => {
      fullListRequests = 0;
      await page.route(
        (url) => url.pathname.startsWith('/analytics/keywords'),
        (route) => {
          const { pathname, searchParams } = new URL(route.request().url());
          if (pathname === '/analytics/keywords') {
            if (searchParams.get('limit') === '0') fullListRequests += 1;
            return route.fulfill({ json: { keywords, total: keywords.length } });
          }
          return route.fulfill({ json: [] });
        }
      );
      await page.goto('/analises');
      await page.getByTestId('aspect-palavras_chave').click();
    });

    test('tabela paginada (15 por página) com busca "contém" disparada por Enter ou ícone', async ({ page }) => {
      const view = page.getByTestId('keywords-general-table-view');
      const rows = view.getByTestId('keywords-general-row');
      const search = view.getByTestId('keywords-general-search');
      await expect(rows).toHaveCount(15);
      await expect(view.getByTestId('pagination-info')).toHaveText('Página 1 de 7');
      // Primeira linha da tabela: Total de todas as frequências (sem filtro): 100*1000 - (0+...+99)
      const total = view.getByTestId('keywords-general-total-row');
      await expect(view.locator('tbody tr').first()).toHaveAttribute('data-testid', 'keywords-general-total-row');
      await expect(total).toContainText('Total');
      await expect(view.getByTestId('keywords-general-total-value')).toHaveText('95.050');
      // Busca e total de palavras únicas ficam na mesma linha
      const searchBox = await search.boundingBox();
      const uniqueBadge = await view.getByText('Total de Palavras-Chave únicas encontradas').boundingBox();
      expect(Math.abs((searchBox.y + searchBox.height / 2) - (uniqueBadge.y + uniqueBadge.height / 2))).toBeLessThan(20);
      const requestsBefore = fullListRequests;

      // Digitar não filtra
      await search.fill('desenv');
      await expect(rows).toHaveCount(15);

      // Enter aplica o filtro (contém, ignora caixa)
      await search.press('Enter');
      await expect(rows).toHaveCount(10);
      await expect(rows.first()).toContainText('Desenvolvimento 0');
      await expect(view.getByTestId('pagination')).toContainText('de 10 resultados');
      await expect(view.getByTestId('pagination-info')).toHaveCount(0);
      // Total soma só as frequências do filtro: 10*1000 - (0+10+...+90)
      await expect(view.getByTestId('keywords-general-total-value')).toHaveText('9.550');

      // Ícone de buscar aplica o filtro (ignora acentos)
      await search.fill('EDUCACAO');
      await expect(rows).toHaveCount(10);
      await view.getByTestId('keywords-general-search-btn').click();
      await expect(rows).toHaveCount(1);
      await expect(rows.first()).toContainText('Educação');
      await expect(view.getByTestId('keywords-general-total-value')).toHaveText('995');

      // Sem resultados
      await search.fill('zzz');
      await search.press('Enter');
      await expect(rows).toHaveCount(0);
      await expect(view).toContainText('Nenhuma palavra-chave encontrada.');
      await expect(view.getByTestId('keywords-general-total-value')).toHaveText('0');

      // Busca vazia volta ao ranking completo; navegação de página
      await search.fill('');
      await search.press('Enter');
      await expect(rows).toHaveCount(15);
      await expect(view.getByTestId('keywords-general-total-value')).toHaveText('95.050');
      await view.getByTestId('pagination-next').click();
      await expect(view.getByTestId('pagination-info')).toHaveText('Página 2 de 7');
      await expect(rows.first()).toContainText('tema-15');
      // O Total continua na primeira linha em qualquer página
      await expect(view.getByTestId('keywords-general-total-row')).toBeVisible();

      // Nova busca volta para a página 1; filtrar/paginar nunca refaz request
      await search.fill('tema');
      await search.press('Enter');
      await expect(view.getByTestId('pagination-info')).toHaveText(/Página 1 de/);
      expect(fullListRequests).toBe(requestsBefore);
    });

    test('Top N (gráfico) só fatia os dados, sem refetch nem recarregar a tela', async ({ page }) => {
      await expect(page.getByTestId('keywords-general-limit')).toHaveCount(0);
      const requestsBefore = fullListRequests;

      // Marca o DOM: se a seção for desmontada/remontada, a marca some
      const heading = page.getByRole('heading', { name: 'Frequência de Palavras-Chave (Geral)' });
      await heading.evaluate((el) => { el.dataset.e2eMark = '1'; });

      await page.getByTitle('Ver Gráfico').first().click();
      const limit = page.getByTestId('keywords-general-limit');
      await expect(limit).toBeVisible();
      await limit.selectOption('10');
      await limit.selectOption('50');
      await limit.selectOption('20');

      await expect(heading).toHaveAttribute('data-e2e-mark', '1');
      expect(fullListRequests).toBe(requestsBefore);
    });
  });
  test.describe('Evolução temporal: seletor de palavras-chave', () => {
    // Ranking já ordenado por frequência; as 5 primeiras entram selecionadas
    const named = [
      ['alfa', 500], ['beta', 400], ['gama', 300], ['delta', 250], ['epsilon', 200],
      ['Educação', 150], ['Desenvolvimento sustentável', 120], ['Desenvolvimento regional', 100],
    ];
    const filler = Array.from({ length: 100 }, (_, i) => [`tema-${i + 1}`, 90 - i * 0.5]);
    const keywords = [...named, ...filler].map(([palavra, frequencia]) => ({ palavra, frequencia }));
    let rankingRequests;
    let evolutionRequests;

    test.beforeEach(async ({ page }) => {
      rankingRequests = 0;
      evolutionRequests = [];
      await page.route(
        (url) => url.pathname.startsWith('/analytics/keywords'),
        (route) => {
          const { pathname, searchParams } = new URL(route.request().url());
          if (pathname === '/analytics/keywords') {
            rankingRequests += 1;
            return route.fulfill({
              json: { keywords, total: keywords.length, total_occurrences: 10000, total_publications: 4000 },
            });
          }
          if (pathname === '/analytics/keywords-evolution') {
            const requested = searchParams.getAll('keywords');
            evolutionRequests.push(requested);
            return route.fulfill({
              json: [2020, 2021].map((year) => ({
                year,
                keywords: Object.fromEntries(requested.map((k) => [k, { total: 1, grades: {}, regions: {} }])),
              })),
            });
          }
          return route.fulfill({ json: [] });
        }
      );
      await page.goto('/analises');
      await page.getByTestId('aspect-palavras_chave').click();
    });

    test('lista abre abaixo do campo, ordenada por frequência, com filtro "contém" e seleção por clique', async ({ page }) => {
      const chips = page.getByTestId('evolution-keyword-chip');
      await expect(chips).toHaveCount(5);
      const input = page.getByTestId('evolution-keyword-input');
      const dropdown = page.getByTestId('evolution-keyword-dropdown');
      const options = page.getByTestId('evolution-keyword-option');
      await expect(dropdown).toHaveCount(0);

      // Foco abre a lista: sem as já selecionadas, mais frequentes primeiro, com a frequência de cada uma
      await input.click();
      await expect(dropdown).toBeVisible();
      await expect(options.first()).toContainText('Educação');
      await expect(options.first().getByTestId('evolution-keyword-option-freq')).toHaveText('150');
      await expect(options.nth(1)).toContainText('Desenvolvimento sustentável');
      await expect(options.nth(2)).toContainText('Desenvolvimento regional');
      await expect(options).toHaveCount(50);
      await expect(page.getByTestId('evolution-keyword-more')).toContainText('Mostrando 50 de');

      // A lista fica logo abaixo do campo
      const box = await input.boundingBox();
      const dropBox = await dropdown.boundingBox();
      expect(dropBox.y).toBeGreaterThanOrEqual(box.y + box.height - 1);

      // Filtro "contém", sem acento nem caixa, mantendo a ordem por frequência
      await input.fill('DESENVOLV');
      await expect(options).toHaveCount(2);
      await expect(options.first()).toContainText('Desenvolvimento sustentável');
      await input.fill('educacao');
      await expect(options).toHaveCount(1);
      await expect(options.first()).toContainText('Educação');
      await input.fill('zzz');
      await expect(page.getByTestId('evolution-keyword-empty')).toBeVisible();

      // Clique no item adiciona o chip e mantém a lista aberta, sem o item escolhido
      await input.fill('desenv');
      await options.first().click();
      await expect(chips).toHaveCount(6);
      await expect(chips.last()).toContainText('Desenvolvimento sustentável');
      // Lista segue aberta, com a busca limpa e sem a palavra escolhida
      await expect(dropdown).toBeVisible();
      await expect(input).toHaveValue('');
      await expect(options.first()).toContainText('Educação');
      await expect(options.filter({ hasText: 'Desenvolvimento sustentável' })).toHaveCount(0);
      await expect.poll(() => evolutionRequests.at(-1)).toContain('Desenvolvimento sustentável');

      // Esc e clique fora fecham a lista
      await input.press('Escape');
      await expect(dropdown).toHaveCount(0);
      await input.click();
      await expect(dropdown).toBeVisible();
      await page.getByRole('heading', { name: 'Evolução Temporal de Palavras-Chave' }).click();
      await expect(dropdown).toHaveCount(0);
    });

    test('teclado: setas + Enter escolhem o item; Enter sem item destacado adiciona o texto digitado', async ({ page }) => {
      const chips = page.getByTestId('evolution-keyword-chip');
      const input = page.getByTestId('evolution-keyword-input');
      const options = page.getByTestId('evolution-keyword-option');
      await expect(chips).toHaveCount(5);

      await input.click();
      await input.press('ArrowDown');
      await input.press('ArrowDown');
      await expect(options.nth(1)).toHaveAttribute('aria-selected', 'true');
      await input.press('Enter');
      await expect(chips).toHaveCount(6);
      await expect(chips.last()).toContainText('Desenvolvimento sustentável');

      // Sem item destacado: casa o texto com a versão formatada da lista (ignora caixa)
      await input.fill('educação');
      await input.press('Enter');
      await expect(chips).toHaveCount(7);
      await expect(chips.last()).toContainText('Educação');

      // Remover um chip devolve a palavra à lista
      await page.getByRole('button', { name: 'Remover Educação' }).click();
      await expect(chips).toHaveCount(6);
      await input.fill('educacao');
      await expect(options).toHaveCount(1);
    });

    test('o ranking é buscado uma vez e compartilhado por tabela, Pareto e seletor', async ({ page }) => {
      await expect(page.getByTestId('keywords-general-row')).toHaveCount(15);
      // Pareto (gráfico) usa o topo do mesmo ranking, sem chamada própria
      await expect(page.locator('#pareto-chart-container')).toBeVisible();
      expect(rankingRequests).toBeLessThanOrEqual(2); // 1 + eventual dupla execução do StrictMode
      const afterLoad = rankingRequests;

      await page.getByTestId('evolution-keyword-input').click();
      await page.getByTestId('evolution-keyword-input').fill('tema');
      expect(rankingRequests).toBe(afterLoad);
    });
  });
  test('tabelas por PPG e por ano: paginadas com 10 itens e label "Quantidade de palavras chave"', async ({ page }) => {
    const ppgs = Array.from({ length: 25 }, (_, i) => ({
      label: `UNI - PPG ${String(i + 1).padStart(2, '0')}`,
      universidade: 'UNI',
      ppg: `PPG ${i + 1}`,
      sigla: 'UNI',
      years_data: {
        Geral: { top_keywords: [{ palavra: `kw-ppg-${i + 1}`, frequencia: 5 }], total_keywords: 1, total_publications: 1 },
      },
    }));
    const years = Array.from({ length: 23 }, (_, i) => ({
      year: 2024 - i,
      top_keywords: [{ palavra: `kw-ano-${2024 - i}`, frequencia: 5 }],
      total_keywords: 1,
      total_publications: 1,
    }));

    await page.route(
      (url) => url.pathname.startsWith('/analytics/keywords'),
      (route) => {
        const { pathname } = new URL(route.request().url());
        if (pathname === '/analytics/keywords') return route.fulfill({ json: { keywords: [], total: 0 } });
        if (pathname === '/analytics/keywords-by-ppg') return route.fulfill({ json: ppgs });
        if (pathname === '/analytics/keywords-by-year') return route.fulfill({ json: years });
        return route.fulfill({ json: [] });
      }
    );

    await page.goto('/analises');
    await page.getByTestId('aspect-palavras_chave').click();

    // PPG: 25 itens -> 3 páginas (10, 10, 5)
    const ppgRows = page.getByTestId('keywords-ppg-row');
    const ppgPager = page.getByTestId('keywords-ppg-pagination');
    await expect(ppgRows).toHaveCount(10);
    await expect(ppgPager.getByTestId('pagination-info')).toHaveText('Página 1 de 3');
    await expect(ppgRows.first()).toContainText('PPG 01');
    await ppgPager.getByTestId('pagination-next').click();
    await expect(ppgRows.first()).toContainText('PPG 11');
    await ppgPager.getByTestId('pagination-last').click();
    await expect(ppgRows).toHaveCount(5);
    await expect(ppgPager.getByTestId('pagination-info')).toHaveText('Página 3 de 3');

    // Ano: 23 itens -> 3 páginas (10, 10, 3), independente da paginação de PPG
    const yearRows = page.getByTestId('keywords-year-row');
    const yearPager = page.getByTestId('keywords-year-pagination');
    await expect(yearRows).toHaveCount(10);
    await expect(yearPager.getByTestId('pagination-info')).toHaveText('Página 1 de 3');
    await expect(yearRows.first()).toContainText('2024');
    await yearPager.getByTestId('pagination-last').click();
    await expect(yearRows).toHaveCount(3);
    await expect(ppgPager.getByTestId('pagination-info')).toHaveText('Página 3 de 3');

    // Labels dos seletores
    await expect(page.locator('label[for="ppg-table-limit-select"]')).toHaveText('Quantidade de palavras chave:');
    await expect(page.locator('label[for="year-table-limit-select"]')).toHaveText('Quantidade de palavras chave:');
  });

  test('evolução temporal: "Exibir total" adiciona linha preta com a soma das palavras', async ({ page }) => {
    const keywords = ['alfa', 'beta', 'gama'].map((palavra, i) => ({ palavra, frequencia: 100 - i }));
    const evo = [2020, 2021, 2022].map((year, i) => ({
      year,
      keywords: {
        alfa: { total: 1 + i, grades: {}, regions: {} },
        beta: { total: 10 * (i + 1), grades: {}, regions: {} },
        gama: { total: 100, grades: {}, regions: {} },
      },
    }));

    await page.route(
      (url) => url.pathname.startsWith('/analytics/keywords'),
      (route) => {
        const { pathname } = new URL(route.request().url());
        if (pathname === '/analytics/keywords') return route.fulfill({ json: { keywords, total: keywords.length } });
        if (pathname === '/analytics/keywords-evolution') return route.fulfill({ json: evo });
        return route.fulfill({ json: [] });
      }
    );

    await page.goto('/analises');
    await page.getByTestId('aspect-palavras_chave').click();

    const chart = page.getByTestId('keyword-evolution-chart');
    const totalLine = chart.locator('.recharts-line path.recharts-curve[stroke="#000000"]');
    await expect(chart.locator('.recharts-line')).toHaveCount(3);
    await expect(totalLine).toHaveCount(0);

    await page.getByLabel('Exibir total').check();
    await expect(chart.locator('.recharts-line')).toHaveCount(4);
    await expect(totalLine).toHaveCount(1);
    await expect(totalLine).toHaveAttribute('stroke-width', '2');
    await expect(chart.locator('.recharts-legend-item-text', { hasText: 'Total' })).toBeVisible();

    // Soma por ano: 2020 = 1+10+100, 2021 = 2+20+100, 2022 = 3+30+100
    await page.getByLabel('Exibir valores nos pontos').check();
    const labels = chart.locator('.recharts-label-list text');
    await expect(labels.filter({ hasText: /^111$/ })).toHaveCount(1);
    await expect(labels.filter({ hasText: /^122$/ })).toHaveCount(1);
    await expect(labels.filter({ hasText: /^133$/ })).toHaveCount(1);

    await page.getByLabel('Exibir total').uncheck();
    await expect(totalLine).toHaveCount(0);

    // A opção só existe na aba de comparação
    await page.getByRole('button', { name: 'Por Região', exact: true }).click();
    await expect(page.getByTestId('evolution-show-total')).toHaveCount(0);
  });
});
