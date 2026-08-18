# Relatório de verificação — Análise de Referências

Data: 17/08/2026  
Escopo: interface `CitationsAnalysis`, API FastAPI, pipeline de extração, persistência e redes cientométricas.

## Resultado executivo

O recurso tem uma arquitetura adequada: pipeline assíncrono em duas fases, normalização de autores, deduplicação de obras, relacionamento N:M entre trabalhos e referências, redes e curadoria de ambiguidades. Entretanto, há falhas que impedem ou comprometem o uso confiável do campo no estado atual.

O problema mais urgente é a lista de citações: existem duas definições consecutivas de `GET /api/citations/list` em `backend/main.py`. A primeira é registrada antes da implementação completa e termina sem retorno; portanto, pode interceptar toda requisição e responder `null`, tornando a aba de lista inutilizável.

Além disso, métricas e a rede de autores usam a publicação de origem gravada em `CitedReference.publication_id`, apesar de o modelo correto de citação ser a tabela N:M `publication_cited_references`. Quando uma referência deduplicada é reutilizada por outro trabalho, a análise deixa de representar essa nova citação.

## Atualização da implementação

As correções críticas deste relatório foram aplicadas em 17/08/2026:

- a rota duplicada da lista foi removida;
- lista, indicadores e redes agora usam a ocorrência N:M de citação, mantendo fallback de leitura para referências legadas;
- filtros do acervo passaram a ser consistentes entre rede, painel e lista;
- exportação GEXF preserva os parâmetros da visualização atual;
- o cache é invalidado após coleta de referências e curadoria;
- curadoria de conflitos passou a exigir perfil administrativo;
- a interface passou a exibir falhas de carregamento e não informa mais totais fixos ou fallback vision inexistente.

Permanecem como melhorias futuras: executar o fallback vision de fato, otimizar a deduplicação para bases grandes e criar uma trilha de auditoria de curadoria por usuário.

## Fluxo verificado

1. Em **Administração**, o operador inicia a detecção de páginas de bibliografia e depois a estruturação por lote.
2. A Fase 1 identifica a faixa de páginas e altera o estado da publicação para `REFERENCES_PARSING`.
3. A Fase 2 extrai referências em blocos de quatro páginas, cria autores canônicos, deduplica referências e registra os vínculos em `publication_cited_references`.
4. Em **Análises > Referências**, a interface oferece redes, indicadores e lista paginada.
5. As redes são servidas por `citation_network_service`; indicadores são calculados em `crud.get_citations_analytics_summary`.

## Achados priorizados

| Prioridade | Achado | Evidência e impacto |
|---|---|---|
| P0 | A rota da lista está duplicada e a primeira implementação é incompleta. | `backend/main.py:2596-2625` registra `GET /api/citations/list` e não retorna; a rota completa só começa em `:2627`. Como as rotas são avaliadas pela ordem de registro, a chamada da aba **Lista de Citações** pode receber `null` em vez de `{total, items}`. |
| P1 | Os indicadores e a co-citação não usam o vínculo N:M que representa cada citação. | O modelo tem `publication_cited_references` (`backend/database/models.py:7-17`) e a coleta reaproveita referências ligando-as a mais trabalhos (`citation_parser.py:1542-1560`). Porém, o resumo itera `CitedReference` (`crud.py:2051-2055`) e a co-citação agrupa por `r.publication_id` (`citation_network_service.py:267-275`). Uma mesma obra citada por duas teses é contada/analisada como se fosse citada apenas pela primeira. |
| P1 | O cache das redes fica obsoleto após extração ou curadoria. | `NETWORK_CACHE_STORE` é consultado e preenchido, mas não há invalidação no projeto (`citation_network_service.py:17-73`). Depois de importar um lote ou resolver autores, a visualização pode continuar mostrando a rede antiga até reiniciar o processo ou alterar os filtros. |
| P1 | O fallback para PDFs escaneados é anunciado como automático, mas está suspenso no backend. | A interface declara processamento automático via vision (`AdminControl.jsx:623`); a Fase 1 apenas cria logs `PENDING_VISION_FALLBACK` e informa que o envio está suspenso (`citation_parser.py:1090-1105`). Isso deixa documentos sem saída operacional para o usuário. |
| P1 | A curadoria de conflitos de autores não exige privilégio administrativo. | `GET /api/citations/pending-conflicts` (`backend/main.py:2188`) e `POST /api/citations/resolve-conflict` (`:2376`) não usam `Depends(require_admin)`, diferentemente das rotas que iniciam/coletam os batches. Um cliente não autenticado pode consultar e alterar a identidade canônica dos autores. |
| P2 | Filtros globais são aplicados de modo inconsistente. | Redes recebem PPG, universidade e região (`CitationsAnalysis.jsx:60-68`), mas o resumo chama `/api/citations/analytics/summary` sem filtros (`api.js:425-427`). A tela pode apresentar um grafo filtrado ao lado de números do acervo inteiro. |
| P2 | O filtro de universidade da lista mistura duas semânticas. | A tela o chama de “Universidade Citada”, porém preenche-o automaticamente com o filtro global da universidade do acervo (`CitationsAnalysis.jsx:103-109`). A API aplica `OR` entre a universidade extraída da referência e a universidade da publicação que a cita (`main.py:2658-2666`), produzindo um conjunto ambíguo. |
| P2 | O arquivo exportado pode não reproduzir a rede exibida. | A interface exporta apenas tipo, limite e Jaccard (`CitationsAnalysis.jsx:135-137`); `api.js:430-432` também não envia `refs_per_pub`, filtros nem período. A rota de exportação não os recebe (`main.py:2742-2757`). |
| P2 | A amostra de referências por trabalho não é determinística nem semanticamente explícita. | A rede bipartida usa `p.cited_references[:refs_per_pub]` (`citation_network_service.py:164-168`), mas o relacionamento não define ordenação. O controle “referências por trabalho” pode selecionar itens diferentes conforme o banco/consulta. |
| P2 | Métricas podem incluir autores ainda pendentes de validação. | A consulta da co-citação filtra referências que tenham algum vínculo aprovado (`citation_network_service.py:245-250`), mas depois percorre todos os autores carregados da referência (`:267-275`), inclusive os com `validation_need=1`. |
| P3 | Falhas de carregamento não são informadas na interface. | As três buscas apenas fazem `console.error` (`CitationsAnalysis.jsx:79-80`, `92-93`, `112-113`); o usuário vê um estado vazio, indistinguível de “não há dados”. |
| P3 | Há conteúdo estatístico fixo na tela. | O texto introdutório e o fallback do total usam `19.324` referências e `182` PDFs. O conteúdo pode divergir da base real e enfraquece a credibilidade do painel. |

## Melhorias recomendadas

### Correções imediatas

1. Remover a primeira definição incompleta de `list_citations`; manter uma única rota com limites validados e `response_model`.
2. Reescrever agregações sobre `publication_cited_references`: a unidade deve ser a ocorrência “publicação citante → referência”, não apenas a referência canônica. Preservar `CitedReference` como cadastro bibliográfico deduplicado.
3. Criar `invalidate_citation_network_cache()` e chamá-la após coleta de Fase 2 e após curadoria; acrescentar TTL ou versão de dados ao cache para segurança adicional.
4. Aplicar `Depends(require_admin)` às rotas de conflitos e registrar o usuário/ação de curadoria em trilha de auditoria.
5. Ou reativar e testar o fallback vision, ou retirar a promessa de processamento automático e disponibilizar uma fila/reprocessamento explícito para os casos pendentes.

### Consistência analítica e UX

1. Definir dois grupos de filtros: **acervo citante** (universidade, PPG, região, período) e **metadados da obra citada** (autor, título, ano, instituição). Não reutilizar um campo para ambos.
2. Aceitar os filtros globais no endpoint de indicadores e apresentá-los no cabeçalho do painel, garantindo que rede, cards e lista cubram o mesmo recorte.
3. Fazer exportação reutilizar exatamente os parâmetros da visualização atual, incluindo `refs_per_pub`, PPG, universidade, região e período.
4. Definir ordenação explícita para a amostra (por frequência global, relevância ou ordem de extração) e expor esse critério no rótulo do controle.
5. Exibir estados de erro recuperáveis na tela, com botão “Tentar novamente”, identificador de job e horário da última atualização.
6. Substituir números fixos por dados retornados pelo backend e informar cobertura: PDFs concluídos, pendentes, falhos e em fallback.

### Qualidade e escala do pipeline

1. Armazenar status e motivo de exclusão por bloco/página, não apenas por publicação, para permitir retomada precisa.
2. Criar índices coerentes com os filtros e deduplicação: hash da referência (já existe), ano/tipo, e índices nas FKs da tabela N:M.
3. Evitar varredura integral em `find_similar_cited_reference` para cada item; prefira consulta indexada por título normalizado/ano e, para autores, junções filtradas.
4. Calcular mediana estatística corretamente para cardinalidade par e documentar que “idade da citação” descarta anos futuros ou acima de 100 anos.
5. Retornar metadados de qualidade junto das métricas: total de vínculos, referências sem ano, autores pendentes e taxa de deduplicação.

## Cobertura de testes necessária

- Teste de integração da rota `/api/citations/list` que garanta resposta paginada, filtros e ausência de rotas duplicadas.
- Cenário com uma referência canônica ligada a duas publicações/PPGs: resumo, co-citação, acoplamento e lista devem contar os dois vínculos.
- Testes de invalidação do cache após importar referências e após resolver um conflito.
- Testes de autorização: usuário comum/anônimo não pode consultar nem resolver conflitos.
- Testes de contrato para exportação: os mesmos parâmetros devem gerar o mesmo conjunto de nós/arestas da API de visualização.
- Teste de ordem estável para `refs_per_pub` e de estados de erro da interface.

Os testes atuais (`backend/tests/test_citations_analytics.py` e `backend/tests/utils/test_citation_collection.py`) verificam partes da construção e da coleta, mas não cobrem a rota de lista, o reuso N:M na análise, autorização, cache nem paridade da exportação.

## Validação realizada e limitações

- A inspeção estática do fluxo, dos modelos, das rotas e dos testes foi concluída.
- `npm run lint` no frontend foi executado com sucesso.
- A execução dos testes Python não foi possível neste ambiente: os interpretadores disponíveis (`.venv` e o runtime do grafo) falharam ao iniciar por **Acesso negado**. Portanto, os achados de backend devem ser confirmados em ambiente com Python executável após as correções.
- O diretório de trabalho já possuía alterações em `backend/main.py`, `backend/utils/citation_network_service.py`, `frontend/src/components/CitationsAnalysis.jsx` e `frontend/src/services/api.js`; nenhuma delas foi alterada nesta verificação.
