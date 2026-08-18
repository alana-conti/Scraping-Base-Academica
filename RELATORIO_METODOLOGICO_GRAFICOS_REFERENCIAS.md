# Relatório metodológico — gráficos de referências bibliográficas

Data de referência: 17/08/2026  
Sistema: Scraping-Base-Academica  
Finalidade: subsidiar a redação da metodologia e a interpretação dos resultados das análises de referências.

## 1. Finalidade e unidade de análise

O módulo analisa as referências bibliográficas extraídas de teses e dissertações do acervo. A unidade fundamental não é apenas o registro bibliográfico deduplicado, mas a **ocorrência de citação**: uma relação entre uma publicação citante e uma referência citada. Essa relação é armazenada na tabela associativa `publication_cited_references`, permitindo que uma mesma obra seja corretamente considerada quando aparece na bibliografia de mais de um trabalho.

O cadastro `CitedReference` armazena os metadados estruturados da obra citada — título, ano, tipo documental, instituição e autores canônicos —, enquanto a relação N:M preserva em quais teses ou dissertações ela foi efetivamente mobilizada. Para registros antigos que ainda possuem apenas a publicação de origem gravada diretamente na referência, o sistema mantém leitura de compatibilidade; as novas análises priorizam o relacionamento N:M.

O fluxo analítico é composto por quatro etapas:

1. identificação das páginas de referências nos PDFs;
2. extração e estruturação das referências;
3. normalização/deduplicação de obras e autores;
4. geração de indicadores, redes e exportações.

Assim, os grafos devem ser interpretados como representações da estrutura bibliográfica do corpus disponível e processado, e não como uma representação exaustiva de toda a produção científica de uma área.

## 2. Escopo, filtros e reprodutibilidade

As redes podem ser recortadas por Programa de Pós-Graduação (PPG), universidade e região da publicação citante. A rede bipartida e a rede de acoplamento entre PPGs também recebem intervalo de anos da publicação citante. Nas redes de co-citação de autores e de obras, o intervalo anual ainda não é aplicado internamente; para essas duas modalidades, recomenda-se registrar no texto os filtros de PPG, universidade e região efetivamente usados.

Cada solicitação é identificada pelos seus parâmetros de rede, limites, limiares e filtros. Há cache em memória para respostas recentes e sua invalidação ocorre após operações de extração ou curadoria. A visualização também pode ser exportada em GEXF para análise externa em Gephi ou VOSviewer. Para reprodutibilidade, recomenda-se registrar em toda figura:

- data da extração/consulta;
- total de teses e dissertações no recorte;
- total de ocorrências de citação;
- filtros aplicados;
- modalidade da rede;
- limite de nós e limiar empregado;
- versão/data de exportação do grafo.

### Consulta tabular de referências

O sistema disponibiliza uma página própria, denominada **Referências**, para consulta integral e rastreável das ocorrências de citação. Essa consulta não é exibida no painel de Análises, que permanece dedicado às redes e aos indicadores gráficos. A tabela é paginada em 50 registros por página, o que permite percorrer todo o conjunto sem carregar simultaneamente a base completa no navegador. Cada linha apresenta autor citado, título, ano, tipo documental, instituição da obra citada e o título da publicação do acervo que realizou a citação.

Essa camada de consulta oferece filtros por autor citado, título citado, tipo documental e instituição da obra citada, além de filtro por **publicação citante**. Este último realiza busca parcial no título da tese ou dissertação do acervo e permite recuperar especificamente a bibliografia utilizada por uma publicação. A API também distingue, quando aplicável, os filtros da obra citada dos filtros do acervo citante (publicação, PPG, universidade e região). Metodologicamente, a tabela deve ser entendida como instrumento de auditoria e conferência dos dados que alimentam os indicadores e as redes: ela permite recuperar a origem de cada ocorrência, verificar casos limítrofes de classificação e documentar decisões de curadoria.

## 3. Rede 1 — Trabalhos ↔ Referências citadas

### Definição

Esta é uma rede bipartida mista. Ela liga os trabalhos do acervo às obras presentes em suas bibliografias. É a modalidade inicial da interface porque permite inspecionar diretamente a relação entre produção local e repertório bibliográfico mobilizado.

### Nós e arestas

| Elemento | Representação | Regra de construção |
|---|---|---|
| Tese/dissertação do acervo | nó azul | publicação citante pertencente ao recorte |
| Referência externa | nó verde | obra citada que não foi reconhecida como outra publicação do acervo |
| Citação bibliográfica | aresta cinza | ligação entre trabalho azul e referência verde |
| Citação interna | traço vermelho fino | ligação direta entre duas teses/dissertações cadastradas no banco |

Uma citação interna é criada somente quando o título estruturado da referência coincide, após remoção de espaços nas extremidades e conversão para minúsculas, com o título de outra publicação do acervo. Os dois nós permanecem azuis; o traço vermelho não representa qualquer referência externa, livro ou artigo. Portanto, ele deve ser interpretado estritamente como evidência de circulação interna de teses e dissertações dentro do banco analisado.

### Amostragem e leitura

O usuário pode limitar a quantidade de trabalhos e o número de referências exibidas por trabalho. Os trabalhos são priorizados pelo total de referências disponíveis no recorte. Dentro de cada trabalho, a seleção atual é ordenada pelo identificador da referência no banco; logo, o controle de “referências por trabalho” é um recurso de legibilidade visual, não uma medida de relevância, impacto ou proximidade semântica. Para análise substantiva, devem ser informados o limite adotado e, quando necessário, a exportação sem limite de referências.

Essa rede é apropriada para responder questões como: quais referências conectam diferentes trabalhos? Quais teses ou dissertações citam outras pesquisas do próprio acervo? Que obras aparecem como pontos de convergência entre produções locais?

## 4. Rede 2 — Co-citação de autores

### Definição

A rede de co-citação de autores é construída a partir dos autores canônicos associados às referências. Dois autores são conectados quando aparecem conjuntamente na bibliografia de uma mesma publicação citante. A co-citação é uma medida clássica de proximidade intelectual baseada no uso conjunto de referências (SMALL, 1973).

### Construção

Para cada tese ou dissertação, o sistema forma o conjunto de autores canônicos com vínculo aprovado. Cada par não ordenado de autores desse conjunto recebe uma unidade de peso. Se o mesmo par reaparece em outras publicações citantes, o peso da aresta é incrementado. Como autores são reunidos em conjunto por publicação, a presença repetida de um mesmo autor em várias referências da mesma tese não multiplica o peso daquele par dentro do mesmo documento.

O tamanho do nó representa a frequência de ocorrência do autor nas referências do recorte. Em visualizações usuais, o sistema calcula centralidade de grau, centralidade de intermediação (*betweenness*) e comunidades. A intermediação identifica nós que se situam em caminhos entre outros nós e deve ser lida como potencial posição de ponte estrutural, não como causalidade ou influência comprovada (FREEMAN, 1977).

### Comunidades Louvain ponderadas

As comunidades são identificadas pelo algoritmo **Louvain** sobre a rede ponderada de co-citação. O peso da aresta corresponde ao número de trabalhos em que o par de autores foi co-citado, de modo que coocorrências recorrentes participam do processo de otimização da modularidade com maior intensidade. A execução utiliza resolução 1,0 e semente 42; esses parâmetros, bem como o valor de modularidade obtido, são retornados junto aos dados da rede para assegurar reprodutibilidade. A cor dos nós identifica a comunidade atribuída nessa execução (BLONDEL et al., 2008).

### Visão geral de todos os autores

Quando se solicita todos os autores, o sistema entra em modo de visão geral. Todos os autores do recorte são mantidos como nós, mas somente pares com número de co-citações igual ou superior ao limiar escolhido são desenhados. O padrão da interface é duas co-citações. Nessa modalidade, o posicionamento é determinístico em espiral de ângulo áureo e não são calculadas modularidade nem intermediação, para evitar custo computacional excessivo. Logo, resultados de comunidades e *betweenness* devem ser reportados apenas nas visualizações usuais, e não na visão geral.

## 5. Rede 3 — Acoplamento bibliográfico entre PPGs

### Definição e fórmula

O acoplamento bibliográfico aproxima dois PPGs quando suas publicações citam obras em comum. Para cada PPG, é formado um conjunto de identificadores de referências citadas. Para dois programas, A e B, a similaridade é calculada por:

$$J(A,B) = \frac{|R_A \cap R_B|}{|R_A \cup R_B|}$$

em que $R_A$ e $R_B$ são os conjuntos de referências de A e B. A aresta é incluída quando o valor de $J$ é igual ou superior ao limiar definido pelo usuário. O peso absoluto da aresta é o número de referências compartilhadas; o valor de Jaccard é a medida normalizada exibida no rótulo. O acoplamento bibliográfico deriva da proposição de Kessler (1963).

### Interpretação

Os nós roxos representam PPGs, nomeados preferencialmente como `SIGLA_PPG (SIGLA_UNIVERSIDADE)`. Uma ligação forte indica maior sobreposição relativa do repertório bibliográfico, não colaboração institucional, identidade temática completa ou relação de orientação. Como o cálculo usa conjuntos de referências, repetidas ocorrências de uma mesma referência dentro de um PPG não aumentam artificialmente a similaridade.

O limiar de Jaccard controla a densidade da figura: valores mais altos preservam apenas aproximações mais fortes e tornam o grafo mais legível; valores menores revelam uma estrutura mais ampla, porém mais densa. O valor empregado precisa constar na legenda ou na nota metodológica da figura.

## 6. Rede 4 — Co-citação de obras e livros

### Definição

Essa rede toma como nós as obras citadas, desde que possuam título estruturado com pelo menos cinco caracteres. Duas obras são conectadas quando são citadas conjuntamente na bibliografia de uma mesma tese ou dissertação. O peso corresponde ao número de trabalhos citantes em que o par coocorre.

O tamanho do nó expressa a frequência de citação da obra no recorte. A visualização usa cores por tipo documental:

| Tipo documental | Cor |
|---|---|
| Livro | laranja |
| Artigo de periódico | azul |
| Capítulo de livro | roxo |
| Dissertação/Tese | verde-água |
| Trabalho em congresso/Anais | rosa |
| Outros | cinza |

A legenda é interativa. Ao desativar uma categoria, a interface remove temporariamente os nós daquele tipo e todas as arestas incidentes, sem alterar a consulta original nem os dados persistidos. Esse filtro é visual; portanto, a imagem ou exportação destinada a publicação deve registrar as categorias mantidas ativas.

### Visão geral de todas as obras

Na opção “Todas as obras”, todos os títulos elegíveis são retornados. Para impedir que milhares de nós e arestas travem o navegador, são desenhadas apenas conexões cujo peso alcança o limiar de co-citação selecionado — padrão de duas ocorrências. Os nós são posicionados em espiral determinística e a simulação de forças é desativada. Esse modo privilegia cobertura e exploração; para leitura detalhada de agrupamentos, recomenda-se aplicar um limite de nós ou exportar o GEXF para uma ferramenta especializada.

É importante não inferir que uma categoria documental ausente da visualização não exista na base. Em versões anteriores, todos os tipos usavam a mesma cor laranja, o que tornava artigos, teses e capítulos visualmente indistinguíveis. A versão atual codifica a categoria documental em cor e disponibiliza o tipo no balão e no painel do nó selecionado.

## 7. Indicadores complementares de referências

Além dos grafos, o painel calcula indicadores sobre as mesmas ocorrências de citação:

- total de ocorrências de referência no recorte;
- total de trabalhos do acervo com ao menos uma ocorrência de citação;
- distribuição por tipo documental;
- instituições mais citadas;
- idade média e mediana das citações;
- distribuição de idades em faixas de 0–5, 6–10, 11–15, 16–20, 21–30 e mais de 30 anos;
- idade média por PPG, exibida apenas quando há pelo menos três citações com ano válido.

A idade de uma referência é calculada por `ano da publicação citante − ano da obra citada`. Apenas valores entre 0 e 100 anos são aceitos, reduzindo o efeito de erros de extração ou datas inconsistentes. O painel apresenta a idade média, a idade mediana (P50), a distribuição por faixas e a idade média por PPG. Esses indicadores descrevem a atualidade e a obsolescência bibliográfica do repertório citado.

## 8. Visualização e desempenho

As redes são renderizadas em duas dimensões com ForceGraph2D. Em tamanhos regulares, a visualização usa a simulação de forças da biblioteca para separar os nós e tornar as conexões exploráveis. O usuário pode ajustar escala dos nós e repulsão.

As modalidades de visão geral — todos os autores ou todas as obras — adotam uma estratégia distinta: posições iniciais determinísticas, arestas filtradas por co-citação mínima, ausência de simulação contínua e enquadramento automático. Essa escolha reduz o custo de renderização e deve ser apresentada como decisão de visualização, não como algoritmo de posicionamento com significado analítico. Distância geométrica, no modo geral, não deve ser interpretada como medida formal de similaridade.

## 9. Limitações e ameaças à validade

1. **Cobertura documental.** Os resultados dependem dos PDFs disponíveis, da identificação correta das páginas de referências e da qualidade da extração.
2. **Metadados incompletos.** Referências sem título estruturado não entram na rede de obras; anos ausentes não entram no cálculo de idade; instituições ausentes não entram no ranking institucional.
3. **Desambiguação de autores.** A rede de autores utiliza somente vínculos aprovados na curadoria. Erros ou pendências de normalização podem alterar a composição das comunidades e das centralidades.
4. **Deduplicação.** Obras semanticamente equivalentes, mas registradas com títulos suficientemente diferentes, podem aparecer como nós distintos. O inverso também exige revisão para evitar fusões indevidas.
5. **Citações internas.** O reconhecimento atual de referência interna depende de correspondência textual de título, sem identificador persistente como DOI, URL ou ORCID; portanto, deve ser lido como indicação conservadora e passível de falso negativo.
6. **Parâmetros de visualização.** Limites de nós, referências por trabalho, limiares de Jaccard e co-citação alteram a densidade observada. Eles devem ser preservados para comparação entre figuras.
7. **Interpretação relacional.** Co-citação, acoplamento e centralidade indicam padrões de associação bibliográfica. Não demonstram influência causal, qualidade, colaboração efetiva ou proximidade temática suficiente por si sós.

## 10. Texto-base para a metodologia

> As análises cientométricas foram construídas a partir das referências bibliográficas extraídas dos PDFs de teses e dissertações do acervo. A unidade de análise foi a ocorrência de citação, definida como a relação entre cada publicação citante e cada obra referenciada. Após a estruturação dos metadados, a deduplicação de obras e a normalização de autores, foram geradas quatro redes complementares: (i) uma rede bipartida entre trabalhos do acervo e referências citadas; (ii) uma rede de co-citação de autores canônicos; (iii) uma rede de acoplamento bibliográfico entre PPGs; e (iv) uma rede de co-citação de obras. A rastreabilidade dos resultados foi assegurada por uma consulta tabular paginada, que permite recuperar os metadados da obra citada e a publicação citante associada a cada ocorrência. Os filtros aplicados foram [informar PPG/universidade/região/período], e os parâmetros de exibição foram registrados para cada figura.

> Na rede bipartida, nós azuis representam teses e dissertações do acervo e nós verdes representam referências externas; citações entre duas publicações já cadastradas foram representadas por arestas vermelhas. Na rede de co-citação de autores, dois autores foram conectados quando citados conjuntamente na bibliografia de uma mesma publicação, e o peso da ligação correspondeu ao número de coocorrências no corpus. Foram calculadas centralidade de grau, centralidade de intermediação e comunidades pelo algoritmo Louvain ponderado (resolução 1,0; semente 42). Na rede de acoplamento bibliográfico, a proximidade entre PPGs foi medida pelo índice de Jaccard entre seus conjuntos de referências. Na rede de obras, duas referências foram conectadas quando citadas conjuntamente por uma mesma tese ou dissertação, com cores correspondentes ao tipo documental.

> As análises foram interpretadas como indicadores de associação bibliográfica e organização relacional do repertório citado. Consequentemente, centralidade, co-citação e acoplamento não foram tratados como evidência de causalidade, impacto ou colaboração direta. A qualidade dos resultados é condicionada pela cobertura do acervo, pela completude dos metadados e pela precisão da extração e da desambiguação de referências e autores.

## 11. Referências teóricas sugeridas

- FREEMAN, L. C. A set of measures of centrality based on betweenness. *Sociometry*, v. 40, n. 1, p. 35–41, 1977. DOI: [10.2307/3033543](https://doi.org/10.2307/3033543).
- KESSLER, M. M. Bibliographic coupling between scientific papers. *American Documentation*, v. 14, n. 1, p. 10–25, 1963. DOI: [10.1002/asi.5090140103](https://doi.org/10.1002/asi.5090140103).
- BLONDEL, V. D. et al. Fast unfolding of communities in large networks. *Journal of Statistical Mechanics: Theory and Experiment*, P10008, 2008. DOI: [10.1088/1742-5468/2008/10/P10008](https://doi.org/10.1088/1742-5468/2008/10/P10008).
- NEWMAN, M. E. J. Modularity and community structure in networks. *Proceedings of the National Academy of Sciences*, v. 103, n. 23, p. 8577–8582, 2006. DOI: [10.1073/pnas.0601602103](https://doi.org/10.1073/pnas.0601602103).
- SMALL, H. Co-citation in the scientific literature: a new measure of the relationship between two documents. *Journal of the American Society for Information Science*, v. 24, n. 4, p. 265–269, 1973. DOI: [10.1002/asi.4630240406](https://doi.org/10.1002/asi.4630240406).

## 12. Referência de implementação

As especificações deste relatório correspondem à implementação atual do serviço de redes de citações, da API de indicadores e da interface de análise. Antes de submeter o texto final, recomenda-se atualizar os totais do corpus e repetir as figuras com os mesmos parâmetros registrados.

## 13. Pipeline de extração, estruturação e normalização autoral

O pipeline é assíncrono e é executado em dois lotes, o que separa a localização da bibliografia da leitura estruturada de cada referência. A figura abaixo pode ser usada, ou adaptada, na descrição metodológica.

```mermaid
flowchart TD
    A["PDF da tese ou dissertação\ncom caminho disponível"] --> B["Extração textual do trecho final\ndo PDF"]
    B --> C{"Texto suficiente?\n≥ 150 caracteres por página, em média"}
    C -- "Não" --> C1["Registro: PENDING_VISION_FALLBACK\nPDF escaneado/imagem"]
    C -- "Sim" --> D["Pré-localização por padrões de cabeçalho\nREFERÊNCIAS / REFERENCES / BIBLIOGRAPHY"]
    D --> E["Lote OpenAI — gpt-5.4-nano\nvalida e informa página inicial/final"]
    E --> F{"Faixa válida\nde referências?"}
    F -- "Não" --> F1["Registro de falha\ne motivo para auditoria"]
    F -- "Sim" --> G["Status: REFERENCES_PARSING\nGuardar páginas inicial e final"]
    G --> H["Extrair a faixa definida\nem blocos de até 4 páginas"]
    H --> I["Lote OpenAI — gpt-5.4-mini\nsegmentar e estruturar referências"]
    I --> J["JSON estrito: texto bruto, autores, título,\nano, tipo documental e instituição"]
    J --> K{"Referência válida?\ntexto bruto ≥ 15 caracteres"}
    K -- "Não" --> K1["Descartar item incompleto"]
    K -- "Sim" --> L["Deduplicar obra e criar vínculo\nN:M com a publicação citante"]
    L --> M["Resolver autores canônicos\ne sinalizar ambiguidade"]
    M --> N{"Vínculo autoral\npendente?"}
    N -- "Não" --> O["Dados aprovados para indicadores\ne redes de co-citação"]
    N -- "Sim" --> P["Curadoria administrativa:\nassociar, criar novo ou manter"]
    P --> O
```

### 13.1 Localização e leitura das referências

Para cada publicação que possui PDF disponível, o sistema extrai texto da parte final do documento. A janela de inspeção corresponde aos últimos 30% das páginas, com mínimo de 30 páginas. Expressões regulares procuram cabeçalhos como “Referências”, “Referências bibliográficas”, “References”, “Bibliography” e “Bibliografia”. Esse resultado é uma pré-localização: o modelo `gpt-5.4-nano`, em lote assíncrono e com temperatura zero, recebe o texto paginado e confirma se a seção é bibliográfica, devolvendo as páginas física inicial e final. Quando a resposta é inválida ou rejeita o trecho como falso positivo, o sistema registra a falha e sua justificativa; quando válida, armazena a faixa e muda o estado da publicação para `REFERENCES_PARSING`.

Na segunda fase, somente as páginas confirmadas são relidas e divididas em blocos de até quatro páginas. O modelo `gpt-5.4-mini`, também em lote e com temperatura zero, segmenta referências individuais e devolve JSON sujeito a esquema estrito. Para cada item, preserva-se o texto bruto e extraem-se, quando identificáveis, a lista ordenada de autores, título, ano, tipo documental e instituição de defesa. O comando instrui o modelo a não inventar campos ausentes, a recompor linhas quebradas e a copiar os autores da referência anterior quando houver marcador de repetição. Itens sem texto bruto ou com menos de 15 caracteres são descartados. Ao término da importação, a publicação passa para `REFERENCES_COMPLETED`.

PDFs cujo texto extraído seja muito escasso — média inferior a 150 caracteres por página — são identificados como documentos escaneados e recebem o estado `PENDING_VISION_FALLBACK`. Na implementação atual, esse encaminhamento é registrado para tratamento futuro; a etapa de visão não é acionada automaticamente. Portanto, tais documentos não devem ser contabilizados como referências efetivamente extraídas até que recebam processamento complementar.

### 13.2 Identidade e deduplicação das obras

A deduplicação ocorre antes da criação de uma nova obra citada. Primeiro, o texto bruto é normalizado apenas para comparação (normalização Unicode NFKC, compactação de espaços e conversão *casefold*) e recebe hash SHA-256. Havendo texto bruto equivalente, a referência já existente é reutilizada. Na ausência de equivalência literal, aplica-se uma segunda regra: título normalizado (minúsculas, pontuação removida e espaços compactados) combinado ao ano; como alternativa, quando há dois ou mais autores resolvidos, utiliza-se o conjunto desses autores com o ano. A correspondência encontrada reutiliza a obra; caso contrário, cria-se um novo registro de referência citada.

Em qualquer dos casos, é gravado o vínculo N:M entre a obra citada e a publicação citante, com proteção contra duplicação do mesmo par. Esse desenho preserva a ocorrência de citação e permite que uma única obra deduplicada seja associada a várias teses ou dissertações. A deduplicação automática reduz variações tipográficas simples, mas não substitui a revisão de registros semanticamente equivalentes que apresentem títulos ou anos muito divergentes.

### 13.3 Normalização e curadoria de autores

O nome extraído é inicialmente aparado e convertido para maiúsculas. A resolução segue uma ordem conservadora: (1) correspondência exata com autor canônico; (2) correspondência com alias previamente aprovado, somente para nomes não abreviados; (3) busca por autores com mesmo sobrenome e mesma inicial do prenome, quando o nome está abreviado; e (4) criação de novo autor canônico se não houver correspondência. Não há remoção automática de diacríticos, expansão de iniciais ou uso de identificadores externos, como ORCID; essas escolhas evitam fusões automáticas excessivamente agressivas.

Todo vínculo de nome abreviado que coincida com candidato existente é armazenado como pendente (`validation_need = 1`), inclusive quando existe apenas um candidato. Havendo mais de um candidato, o sistema mantém uma associação provisória apenas para registrar o caso, mas exige confirmação humana. Vínculos sem ambiguidade recebem `validation_need = 0`. A tabela associativa entre referência e autor conserva também a ordem de autoria, de modo que os metadados bibliográficos não se reduzem a um conjunto sem ordenação.

Na curadoria administrativa, o responsável pode: associar o registro a um autor canônico existente; criar um novo autor canônico; ou confirmar o autor provisoriamente atribuído. A associação pode, quando autorizada, criar alias e resolver em lote pendências do mesmo nome. Somente vínculos aprovados são usados na construção da rede de co-citação de autores. Assim, a etapa de curadoria é parte constitutiva do dado analítico, e não simples correção visual posterior.

### 13.4 Texto-base específico para a metodologia

> As referências foram obtidas por pipeline assíncrono em duas fases. Inicialmente, extraiu-se o texto da porção final de cada PDF e identificaram-se possíveis cabeçalhos bibliográficos por expressões regulares. Um modelo de linguagem validou a faixa física de páginas correspondente às referências. Em seguida, o conteúdo dessa faixa foi dividido em blocos de até quatro páginas e submetido a nova extração estruturada, que segmentou as referências e retornou texto bruto, autores, título, ano, tipo documental e instituição, em JSON com esquema estrito. Registros insuficientes ou respostas inválidas foram registrados para auditoria; PDFs escaneados com baixa densidade textual foram separados para processamento visual futuro.

> As obras citadas foram deduplicadas prioritariamente por equivalência do texto bruto normalizado e, de forma complementar, por título e ano ou por conjunto de autores e ano. Cada obra foi então vinculada à publicação citante em relação muitos-para-muitos. A normalização de autores combinou correspondência exata, aliases aprovados e identificação por sobrenome e inicial. Nomes abreviados ou potencialmente homônimos foram encaminhados à curadoria humana; somente associações autorais aprovadas foram empregadas na rede de co-citação. Esse procedimento preservou a rastreabilidade entre o PDF, a referência extraída, a obra normalizada, a publicação citante e as decisões de desambiguação.
