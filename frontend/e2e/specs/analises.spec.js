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

  test('Temática: trocar motor não refaz thematic-data nem duplica métricas', async ({ page }) => {
    const calls = { thematic: 0, intra: 0, inter: 0 };
    const point = { id: 1, titulo: 'Tese', universidade: 'FURB', programa: 'PPGDR', sigla: 'PPGDR', regiao: 'SUL', nota_capes: 5, tipo: 'Dissertação', similaridade: 0.5, similaridade_ia: 0.6, x: 0.1, y: 0.2, z: 0.3, x_ia: 0.1, y_ia: 0.2, z_ia: 0.3 };
    await page.route('**/analytics/thematic-data*', (r) => { calls.thematic++; return r.fulfill({ json: [point] }); });
    await page.route('**/analytics/metrics/intra-cluster*', (r) => { calls.intra++; return r.fulfill({ json: [] }); });
    await page.route('**/analytics/metrics/inter-cluster*', (r) => { calls.inter++; return r.fulfill({ json: { nodes: [], links: [], matrix: [], labels: [] } }); });

    await page.goto('/analises');
    await page.getByTestId('aspect-tematica').click();
    await expect(page.getByTestId('metricas-lsa')).toBeVisible();
    await expect.poll(() => calls.inter).toBeGreaterThan(0);
    await page.waitForTimeout(300); // StrictMode (dev) duplica efeitos na montagem: mede só o delta da troca
    const before = { ...calls };

    await page.getByTestId('engine-tfidf').click();
    await expect.poll(() => calls.inter).toBe(before.inter + 1);
    await page.waitForTimeout(300); // janela para um eventual fetch duplicado aparecer
    expect(calls).toEqual({ thematic: before.thematic, intra: before.intra + 1, inter: before.inter + 1 });
    await expect(page.getByTestId('tematica-root')).toBeVisible();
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

  test('palavras-chave por PPG: colunas de exclusividade, ordenação antes da paginação e ranking', async ({ page }) => {
    // 12 PPGs; PPG 1 é o menos exclusivo e PPG 12 o mais (ordem do backend = ordem de PPG)
    const ppgs = Array.from({ length: 12 }, (_, i) => ({
      label: `UNI - PPG ${String(i + 1).padStart(2, '0')}`,
      universidade: 'UNI',
      ppg: `PPG ${i + 1}`,
      sigla: 'UNI',
      distinct_keywords: 100,
      unique_keywords: (i + 1) * 5,
      unique_pct: (i + 1) * 5,
      system_distinct_keywords: 1000,
      system_unique_pct: (i + 1) * 0.5,
      years_data: {
        Geral: { top_keywords: [{ palavra: `kw-ppg-${i + 1}`, frequencia: 5 }], total_keywords: 1, total_publications: 1 },
      },
    }));

    await page.route(
      (url) => url.pathname.startsWith('/analytics/keywords'),
      (route) => {
        const { pathname } = new URL(route.request().url());
        if (pathname === '/analytics/keywords') return route.fulfill({ json: { keywords: [], total: 0 } });
        if (pathname === '/analytics/keywords-by-ppg') return route.fulfill({ json: ppgs });
        return route.fulfill({ json: [] });
      }
    );

    await page.goto('/analises');
    await page.getByTestId('aspect-palavras_chave').click();

    const rows = page.getByTestId('keywords-ppg-row');
    await expect(rows.first()).toContainText('PPG 01');
    await expect(rows.first().getByTestId('ppg-total-publications')).toHaveText('1');
    // Total de trabalhos é a última coluna
    await expect(page.locator('[data-testid="keywords-ppg-table"] thead th').last()).toHaveText('Total Trabalhos');
    await expect(rows.first().getByTestId('ppg-distinct')).toHaveText('100');
    await expect(rows.first().getByTestId('ppg-unique')).toHaveText('5');
    await expect(rows.first().getByTestId('ppg-unique-pct')).toHaveText('5%');
    await expect(rows.first().getByTestId('ppg-system-unique-pct')).toHaveText('0.5%');

    // Helper por coluna: só a explicação da coluna sob o mouse fica visível (opacity, não display)
    const helpExclusivas = page.getByTestId('ppg-help-unique_keywords');
    const helpDistintas = page.getByTestId('ppg-help-distinct_keywords');
    await expect(helpExclusivas).toHaveCSS('opacity', '0');
    for (const key of ['distinct_keywords', 'unique_keywords', 'unique_pct', 'system_unique_pct']) {
      await expect(page.getByTestId(`ppg-help-icon-${key}`)).toBeVisible();
    }
    await expect(page.getByTestId('ppg-help-icon-total_keywords')).toHaveCount(0);
    await page.getByTestId('ppg-sort-unique_keywords').hover();
    await expect(helpExclusivas).toHaveCSS('opacity', '1');
    await expect(helpExclusivas).toContainText('aparecem em publicações de nenhum outro PPG');
    await expect(helpDistintas).toHaveCSS('opacity', '0');
    await page.mouse.move(0, 0);
    await expect(helpExclusivas).toHaveCSS('opacity', '0');

    // Ordena por % exclusivas (desc): o ranking global vem antes da paginação
    await page.getByTestId('ppg-sort-unique_pct').click();
    await expect(rows.first()).toContainText('PPG 12');
    await expect(rows).toHaveCount(10);
    await page.getByTestId('keywords-ppg-pagination').getByTestId('pagination-next').click();
    await expect(rows.first()).toContainText('PPG 02');
    // Alternar a direção volta à página 1
    await page.getByTestId('ppg-sort-unique_pct').click();
    await expect(page.getByTestId('keywords-ppg-pagination').getByTestId('pagination-info')).toHaveText('Página 1 de 2');
    await expect(rows.first()).toContainText('PPG 01');

    // Ranking de exclusividade
    await page.getByTestId('ppg-view-uniqueness').click();
    await expect(page.getByTestId('keywords-uniqueness-chart')).toBeVisible();
    await page.locator('#ppg-unique-metric-select').selectOption('unique_keywords');
    await expect(page.getByTestId('keywords-uniqueness-chart')).toBeVisible();
  });

  test('palavras-chave por PPG: ordem padrão é por total de palavras-chave (não por trabalhos)', async ({ page }) => {
    // total de trabalhos decrescente na ordem do backend; total de palavras-chave: B > C > A
    const mk = (n, kws, pubs) => ({
      label: `UNI - PPG ${n}`, universidade: 'UNI', ppg: `PPG ${n}`, sigla: 'UNI',
      years_data: { Geral: { top_keywords: [{ palavra: `kw-${n}`, frequencia: 1 }], total_keywords: kws, total_publications: pubs } },
    });
    const ppgs = [mk('A', 10, 300), mk('B', 30, 200), mk('C', 20, 100)];

    await page.route(
      (url) => url.pathname.startsWith('/analytics/keywords'),
      (route) => {
        const { pathname } = new URL(route.request().url());
        if (pathname === '/analytics/keywords') return route.fulfill({ json: { keywords: [], total: 0 } });
        if (pathname === '/analytics/keywords-by-ppg') return route.fulfill({ json: ppgs });
        return route.fulfill({ json: [] });
      }
    );

    await page.goto('/analises');
    await page.getByTestId('aspect-palavras_chave').click();

    const rows = page.getByTestId('keywords-ppg-row');
    await expect(rows.nth(0)).toContainText('PPG B');
    await expect(rows.nth(1)).toContainText('PPG C');
    await expect(rows.nth(2)).toContainText('PPG A');
    await expect(rows.nth(0).getByTestId('ppg-total-publications')).toHaveText('200');

    // Clicar no cabeçalho inverte a direção
    await page.getByTestId('ppg-sort-total_keywords').click();
    await expect(rows.nth(0)).toContainText('PPG A');
  });

  test('evolução temporal: agrupar por década troca linhas por barras, com aviso em década parcial', async ({ page }) => {
    const keywords = ['alfa', 'beta'].map((palavra, i) => ({ palavra, frequencia: 100 - i }));
    // 1998-2024: 1990s e 2020s incompletas; alfa = 1/ano, beta = 2/ano
    const evo = Array.from({ length: 27 }, (_, i) => ({
      year: 1998 + i,
      keywords: {
        alfa: { total: 1, grades: { 3: 0, 4: 0, 5: 1, 6: 0, 7: 0 }, regions: { SUL: 1 } },
        beta: { total: 2, grades: { 3: 0, 4: 0, 5: 2, 6: 0, 7: 0 }, regions: { SUL: 2 } },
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
    // A linha única de controles só cabe no layout (max-w-7xl) com fontes de métricas estreitas.
    // Fixa uma fonte metricamente idêntica à Arial para o resultado não depender das fontes do runner.
    await page.addStyleTag({ content: '*{font-family:Arial,"Liberation Sans",Helvetica,sans-serif !important}' });

    const chart = page.getByTestId('keyword-evolution-chart');
    const xTicks = chart.locator('svg text').filter({ hasText: /^\d{4}-\d{4}\*?$/ });

    // Tipo de gráfico é um seletor e cabe na mesma linha dos demais controles
    const chartType = page.getByTestId('evolution-chart-type');
    await expect(chartType).toHaveValue('comparison');
    await expect(chartType.locator('option')).toHaveText(['Comparação Temporal', 'Comparação Temporal (%)', 'Frequência Total', 'Por Nota CAPES', 'Por Região']);
    const typeBox = await chartType.boundingBox();
    for (const box of [
      await page.getByTestId('evolution-group-by').boundingBox(),
      await page.getByLabel('Exibir valores nos pontos').boundingBox(),
      await page.getByLabel('Exibir total').boundingBox(),
    ]) {
      expect(Math.abs((box.y + box.height / 2) - (typeBox.y + typeBox.height / 2))).toBeLessThan(15);
    }
    // Tipo de gráfico à esquerda; demais opções coladas à direita da linha
    const header = await page.getByTestId('evolution-chart-type').locator('xpath=ancestor::div[contains(@class,"justify-between")][1]').boundingBox();
    const totalBox = await page.getByTestId('evolution-show-total').boundingBox();
    const typeLabelBox = await page.getByText('Tipo de gráfico:').boundingBox();
    expect(typeLabelBox.x - header.x).toBeLessThan(40);
    expect(header.x + header.width - (totalBox.x + totalBox.width)).toBeLessThan(40);

    // Padrão: por ano, em linhas
    await expect(page.getByTestId('evolution-group-year')).toHaveAttribute('aria-pressed', 'true');
    await expect(chart.locator('.recharts-line')).toHaveCount(2);
    await expect(page.getByTestId('evolution-partial-note')).toHaveCount(0);

    // Década: barras agrupadas, rótulos com intervalo completo e asterisco nas parciais
    await page.getByTestId('evolution-group-decade').click();
    await expect(page.getByTestId('evolution-group-decade')).toHaveAttribute('aria-pressed', 'true');
    await expect(chart.locator('.recharts-line')).toHaveCount(0);
    await expect(chart.locator('.recharts-bar')).toHaveCount(2);
    await expect(chart.locator('.recharts-bar-rectangle')).toHaveCount(8);
    await expect(xTicks).toHaveText(['1990-1999*', '2000-2009', '2010-2019', '2020-2029*']);
    const note = page.getByTestId('evolution-partial-note');
    await expect(note).toContainText('1990-1999 (dados de 1998 a 1999)');
    await expect(note).toContainText('2020-2029 (dados de 2020 a 2024)');
    await expect(note).not.toContainText('2000-2009');

    // Valores somados por década: alfa 2/10/10/5, beta 4/20/20/10
    await page.getByLabel('Exibir valores nos pontos').check();
    const labels = chart.locator('.recharts-label-list text');
    await expect(labels.filter({ hasText: /^20$/ })).toHaveCount(2);
    await expect(labels.filter({ hasText: /^5$/ })).toHaveCount(1);

    // Total: terceira série (soma de alfa + beta)
    await page.getByLabel('Exibir total').check();
    await expect(chart.locator('.recharts-bar')).toHaveCount(3);
    await expect(labels.filter({ hasText: /^30$/ })).toHaveCount(2);

    // Tooltip da década parcial
    await chart.locator('.recharts-bar-rectangle').last().hover();
    await expect(chart.locator('.recharts-tooltip-wrapper')).toContainText('Período parcial: dados de 2020 a 2024');

    // Nota e Região mantêm a década (5 séries cada)
    await page.getByTestId('evolution-chart-type').selectOption('grade');
    await expect(chart.locator('.recharts-bar')).toHaveCount(5);
    await expect(xTicks).toHaveText(['1990-1999*', '2000-2009', '2010-2019', '2020-2029*']);
    await page.getByTestId('evolution-chart-type').selectOption('region');
    await expect(chart.locator('.recharts-bar')).toHaveCount(5);

    // Frequência Total não tem eixo de tempo: o seletor some
    await page.getByTestId('evolution-chart-type').selectOption('total');
    await expect(page.getByTestId('evolution-group-by')).toHaveCount(0);

    // Voltar para ano restaura as linhas
    await page.getByTestId('evolution-chart-type').selectOption('comparison');
    await page.getByTestId('evolution-group-year').click();
    await expect(chart.locator('.recharts-line')).toHaveCount(3);
    await expect(page.getByTestId('evolution-partial-note')).toHaveCount(0);
  });

  test('evolução temporal: Comparação Temporal (%) divide pelos trabalhos com palavras-chave, por ano e por década', async ({ page }) => {
    const keywords = ['alfa', 'beta'].map((palavra, i) => ({ palavra, frequencia: 100 - i }));
    const kw = (total) => ({ total, grades: {}, regions: {} });
    // alfa: 1/2/10/5 trabalhos; beta: 0/4/0/5 (beta ausente nos anos sem ocorrência)
    const evo = [
      { year: 2018, keywords: { alfa: kw(1) } },
      { year: 2019, keywords: { alfa: kw(2), beta: kw(4) } },
      { year: 2020, keywords: { alfa: kw(10) } },
      { year: 2021, keywords: { alfa: kw(5), beta: kw(5) } },
    ];
    // Denominador: trabalhos com palavras-chave por ano (2010s = 30, 2020s = 90)
    const pubsByYear = [{ year: 2018, total: 10 }, { year: 2019, total: 20 }, { year: 2020, total: 40 }, { year: 2021, total: 50 }];

    await page.route(
      (url) => url.pathname.startsWith('/analytics/keywords') || url.pathname === '/analytics/publications-by-year',
      (route) => {
        const { pathname } = new URL(route.request().url());
        if (pathname === '/analytics/keywords') return route.fulfill({ json: { keywords, total: keywords.length } });
        if (pathname === '/analytics/keywords-evolution') return route.fulfill({ json: evo });
        if (pathname === '/analytics/publications-by-year') return route.fulfill({ json: pubsByYear });
        return route.fulfill({ json: [] });
      }
    );

    await page.goto('/analises');
    await page.getByTestId('aspect-palavras_chave').click();

    const chart = page.getByTestId('keyword-evolution-chart');
    const labels = chart.locator('.recharts-label-list text');
    await page.getByTestId('evolution-chart-type').selectOption('percent');

    // Por ano: uma linha por palavra, eixo Y em %, sem a opção "Exibir total"
    await expect(chart.locator('.recharts-line')).toHaveCount(2);
    await expect(chart.getByText('Trabalhos com o termo (%)')).toBeVisible();
    await expect(page.getByTestId('evolution-show-total')).toHaveCount(0);
    await expect(page.getByTestId('evolution-percent-note')).toContainText('trabalhos com palavras-chave preenchidas');
    await page.getByLabel('Exibir valores nos pontos').check();
    // alfa: 10% / 10% / 25% / 10%; beta: 0% / 20% / 0% / 10%
    await expect(labels.filter({ hasText: /^25%$/ })).toHaveCount(1);
    await expect(labels.filter({ hasText: /^20%$/ })).toHaveCount(1);
    await expect(labels.filter({ hasText: /^10%$/ })).toHaveCount(4);
    await expect(labels.filter({ hasText: /^0%$/ })).toHaveCount(2);

    // Por década: soma o numerador e o denominador antes de dividir (não é média dos anos)
    await page.getByTestId('evolution-group-decade').click();
    await expect(chart.locator('.recharts-bar')).toHaveCount(2);
    await expect(chart.locator('svg text').filter({ hasText: /^\d{4}-\d{4}\*?$/ })).toHaveText(['2010-2019*', '2020-2029*']);
    // alfa: 3/30 = 10% e 15/90 = 16.67%; beta: 4/30 = 13.33% e 5/90 = 5.56%
    for (const value of ['10%', '16.67%', '13.33%', '5.56%']) {
      await expect(labels.filter({ hasText: new RegExp(`^${value}$`) })).toHaveCount(1);
    }
    await chart.locator('.recharts-bar-rectangle').last().hover();
    await expect(chart.locator('.recharts-tooltip-wrapper')).toContainText('90 trabalhos com palavras-chave');
    await expect(page.getByTestId('evolution-partial-note')).toContainText('2020-2029 (dados de 2020 a 2021)');
  });

  test('evolução temporal: Comparação Temporal (%) exibe a série "qualquer das palavras" (cada trabalho conta uma vez)', async ({ page }) => {
    const keywords = ['alfa', 'beta'].map((palavra, i) => ({ palavra, frequencia: 100 - i }));
    const kw = (total) => ({ total, grades: {}, regions: {} });
    // any < alfa + beta nos anos em que algum trabalho tem as duas palavras
    const evo = [
      { year: 2018, any: 1, keywords: { alfa: kw(1) } },
      { year: 2019, any: 5, keywords: { alfa: kw(2), beta: kw(4) } },
      { year: 2020, any: 10, keywords: { alfa: kw(10) } },
      { year: 2021, any: 7, keywords: { alfa: kw(5), beta: kw(5) } },
    ];
    const pubsByYear = [{ year: 2018, total: 10 }, { year: 2019, total: 20 }, { year: 2020, total: 40 }, { year: 2021, total: 50 }];

    await page.route(
      (url) => url.pathname.startsWith('/analytics/keywords') || url.pathname === '/analytics/publications-by-year',
      (route) => {
        const { pathname } = new URL(route.request().url());
        if (pathname === '/analytics/keywords') return route.fulfill({ json: { keywords, total: keywords.length } });
        if (pathname === '/analytics/keywords-evolution') return route.fulfill({ json: evo });
        if (pathname === '/analytics/publications-by-year') return route.fulfill({ json: pubsByYear });
        return route.fulfill({ json: [] });
      }
    );

    await page.goto('/analises');
    await page.getByTestId('aspect-palavras_chave').click();

    const chart = page.getByTestId('keyword-evolution-chart');
    const labels = chart.locator('.recharts-label-list text');

    // A opção só existe no gráfico %
    await expect(page.getByTestId('evolution-show-any')).toHaveCount(0);
    await page.getByTestId('evolution-chart-type').selectOption('percent');
    await expect(chart.locator('.recharts-line')).toHaveCount(2);
    await page.getByLabel('Exibir qualquer das palavras').check();

    // Por ano: linha preta extra; 2021 = 7/50 = 14% (alfa e beta somam 10 trabalhos, mas 3 têm as duas)
    const anyLine = chart.locator('.recharts-line path.recharts-curve[stroke="#000000"]');
    await expect(chart.locator('.recharts-line')).toHaveCount(3);
    await expect(anyLine).toHaveCount(1);
    await expect(chart.locator('.recharts-legend-item-text', { hasText: 'Qualquer das palavras' })).toBeVisible();
    await expect(page.getByTestId('evolution-percent-note')).toContainText('conta cada trabalho uma vez');
    await page.getByLabel('Exibir valores nos pontos').check();
    await expect(labels.filter({ hasText: /^14%$/ })).toHaveCount(1);

    // Por década: soma antes de dividir. any: (1+5)/30 = 20% e (10+7)/90 = 18.89%
    await page.getByTestId('evolution-group-decade').click();
    await expect(chart.locator('.recharts-bar')).toHaveCount(3);
    await expect(labels.filter({ hasText: /^20%$/ })).toHaveCount(1);
    await expect(labels.filter({ hasText: /^18\.89%$/ })).toHaveCount(1);

    // Desmarcar remove a série; trocar de gráfico esconde a opção
    await page.getByLabel('Exibir qualquer das palavras').uncheck();
    await expect(chart.locator('.recharts-bar')).toHaveCount(2);
    await page.getByTestId('evolution-chart-type').selectOption('comparison');
    await expect(page.getByTestId('evolution-show-any')).toHaveCount(0);
  });

  test('evolução temporal: Comparação Temporal (%) avisa quando o total por ano não carrega', async ({ page }) => {
    const keywords = ['alfa'].map((palavra) => ({ palavra, frequencia: 10 }));
    await page.route(
      (url) => url.pathname.startsWith('/analytics/keywords') || url.pathname === '/analytics/publications-by-year',
      (route) => {
        const { pathname } = new URL(route.request().url());
        if (pathname === '/analytics/keywords') return route.fulfill({ json: { keywords, total: keywords.length } });
        if (pathname === '/analytics/keywords-evolution') {
          return route.fulfill({ json: [{ year: 2020, keywords: { alfa: { total: 1, grades: {}, regions: {} } } }] });
        }
        if (pathname === '/analytics/publications-by-year') return route.fulfill({ status: 500, json: {} });
        return route.fulfill({ json: [] });
      }
    );

    await page.goto('/analises');
    await page.getByTestId('aspect-palavras_chave').click();
    await page.getByTestId('evolution-chart-type').selectOption('percent');
    await expect(page.getByTestId('evolution-percent-unavailable')).toBeVisible();
    // Os demais gráficos seguem funcionando
    await page.getByTestId('evolution-chart-type').selectOption('comparison');
    await expect(page.getByTestId('keyword-evolution-chart').locator('.recharts-line')).toHaveCount(1);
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
    await page.getByTestId('evolution-chart-type').selectOption('region');
    await expect(page.getByTestId('evolution-show-total')).toHaveCount(0);
  });
});
