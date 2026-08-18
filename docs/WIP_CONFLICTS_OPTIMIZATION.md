# WIP — Otimização de Conflitos de Autores Citados

Este documento registra o direcionamento acordado para reduzir a carga de
curadoria de autores citados. É um documento de trabalho: não altera, por si
só, o comportamento do pipeline.

## Objetivo

Automatizar apenas resoluções que tenham evidência suficiente, mantendo a
curadoria humana por referência para os casos em que a mesma abreviação pode
representar pessoas diferentes.

O objetivo não é diminuir a fila a qualquer custo. Uma associação errada entre
autores é mais prejudicial que uma pendência para revisão.

## Estado atual

### Regra desejada para nomes abreviados

Um nome abreviado, como `CONTI, A.` ou `MILTON, S.`, deve continuar pendente
para curadoria, mesmo que exista apenas um candidato canônico local. A presença
de um único candidato não prova identidade: outros homônimos ainda podem não
ter sido inseridos na base.

A única exceção é um *match* exato em `AuthorAlias`. Um alias é uma decisão
explícita da curadoria de que aquela grafia — inclusive abreviada — pode ser
resolvida automaticamente para um autor canônico. A tabela começa vazia; o
pipeline nunca cria aliases por conta própria.

Aliases devem ser reservados para grafias suficientemente específicas, quando
o curador deseja que ocorrências futuras sejam resolvidas automaticamente.

### Implementação atual

`resolve_author_entity()` mantém abreviações como pendentes quando há um ou
mais candidatos por sobrenome + primeira inicial. Isto implementa a regra
conservadora desejada para o caso sem alias.

A busca em `author_aliases` agora cobre **todos** os formatos de nome,
inclusive abreviados: um alias explícito como `CONTI, A.` resolve para o autor
canônico correspondente com `validation_need=False`, mesmo havendo múltiplos
candidatos locais. A função aceita o alias somente quando a consulta retorna
exatamente um alvo e não usa mais `.first()`. O alias é consultado **antes** do
match exato: um provisório órfão com o mesmo nome não mascara a decisão da
curadoria.

A resolução de conflitos também remove o autor provisório quando ele fica
órfão (zero vínculos restantes) após **Mesclar** ou **Criar Novo**, com ou sem
lote. **Aprovar** nunca remove. Sem essa remoção, um provisório não confirmado
continuaria aprovando ocorrências futuras por match exato, contrariando a
política conservadora.

Permanece uma lacuna na parte 1:

1. A tabela permite o mesmo `alias_name` para autores canônicos distintos,
   pois sua restrição de unicidade é por `(canonical_author_id, alias_name)`.
   A função de resolução trata aliases inconsistentes como pendência segura
   (nunca escolhe um alvo silenciosamente), mas a unicidade global do
   `alias_name` ainda não é garantida no banco — auditoria e migração pendentes.

O endpoint de curadoria possui a opção `auto_resolve_alias`. Sem essa opção,
“Mesclar” resolve somente o vínculo da referência atual e não cria alias.
Quando a opção é marcada, a criação do alias é uma decisão explícita de
automação: além de criar o alias, o sistema resolve os demais vínculos
pendentes associados ao mesmo autor temporário. Esse lote é intencional e não
deve ocorrer sem a opção marcada.

As ações **Criar Novo** e **Aprovar** têm um lote explícito independente:
“Aplicar a todos os vínculos pendentes deste autor provisório”. A interface
primeiro apresenta a quantidade de vínculos afetados e pede confirmação. O
escopo é sempre `canonical_author_id` igual ao autor provisório selecionado;
autores provisórios distintos não são afetados.

- **Criar Novo** cria um único autor canônico e move para ele todos os vínculos
  pendentes desse autor provisório, preservando a ordem de autoria e aprovando
  os vínculos. Não cria alias.
- **Aprovar** mantém o autor canônico já vinculado e apenas marca todos esses
  vínculos pendentes como aprovados. Não cria autor nem alias.
- Se o nome em **Criar Novo** não for alterado, a interface trata a ação como
  **Aprovar**, inclusive para o lote.

### Curadoria atual

A tela `AdminControl` continuará, inicialmente, organizada por referência. O
agrupamento por autor pode ser reavaliado quando houver sugestões baseadas em
evidência externa, mas não é pré-requisito e não autoriza resolução em lote.

## Estratégia em cinco etapas

| Etapa | Estado | Resultado esperado |
|---|---|---|
| 1. Política determinística e aliases seguros | Concluída* | Abreviações pendentes por padrão; aliases explícitos, inclusive abreviados, resolvem os vínculos pendentes e as ocorrências futuras do mesmo autor temporário, sem escolher um alvo ambíguo. *A auditoria e a migração da unicidade global do `alias_name` ficam como pendência registrada (ver abaixo). |
| 2. Piloto OpenAlex orientado à obra | Planejada | Para uma referência com título/ano confiáveis, localizar primeiro a obra e usar seus autores como evidência, sem alteração automática em baixa confiança. |
| 3. Resolvedor híbrido com confiança auditável | Planejada | Combinar regra local, título/ano, coautores e OpenAlex; classificar em automático, sugestão para curadoria ou pendente. |
| 4. Fontes complementares | Planejada | Usar DOI/Crossref e ORCID como evidências adicionais; avaliar Lattes separadamente pela disponibilidade e manutenção. |
| 5. Assistência à curadoria | Planejada | Manter a tela por referência, exibindo candidato sugerido, evidências e prioridade. LLM, se usado, será somente um rankeador/sugeridor. |

## Plano de execução — Etapa 1

### 1. Confirmar e tornar explícita a política

Atualizar `AUTHOR_DEDUPLICATION.md` e as docstrings para declarar:

- match exato de `CanonicalAuthor`: automático;
- match exato e não ambíguo de `AuthorAlias`: automático, inclusive para
  abreviações;
- abreviação sem alias: sempre pendente, independentemente da quantidade de
  candidatos locais;
- alias nunca é criado pelo pipeline;
- “Mesclar” sem automação resolve somente a referência atual e não cria alias;
- criar alias pela opção explícita de automação resolve os demais vínculos
  pendentes do mesmo autor temporário.
- o lote de **Criar Novo** ou **Aprovar** é opcional, confirmado na interface
  e afeta somente pendências do mesmo autor provisório; não cria aliases.

**Implementado** — a política acima está declarada em
`docs/AUTHOR_DEDUPLICATION.md`, na docstring de `resolve_author_entity()` e
implementada no código.

### 2. Tornar aliases determinísticos e seguros

Antes de liberar aliases abreviados, executar uma auditoria dos aliases
existentes, normalizados em caixa alta, para localizar o mesmo `alias_name`
ligado a mais de um autor canônico.

Definir e aplicar unicidade global para `alias_name` após tratar eventuais
duplicidades. Isso pode exigir uma migração SQLite que valide os dados antes de
criar o índice único. Enquanto a garantia de banco não existir, a função de
resolução deve aceitar um alias somente se a consulta retornar exatamente um
autor; múltiplos resultados nunca podem cair em `.first()`.

### 3. Alterar a resolução

Em `resolve_author_entity()`:

1. normalizar `raw_author`;
2. procurar aliases para **todos** os formatos de nome, inclusive abreviados;
   o alias vence o match exato: é decisão explícita da curadoria, enquanto um
   canônico com o mesmo nome pode ser um provisório órfão;
3. se houver exatamente um alvo de alias, retornar seu ID com
   `validation_need=False`;
4. se houver aliases inconsistentes, não escolher um deles silenciosamente;
   registrar/retornar pendência de forma segura até a migração sanar o dado;
5. procurar o autor canônico exato;
6. se não houver alias nem match exato, preservar a regra atual: abreviações
   permanecem pendentes, inclusive com um único candidato.

**Implementado** (itens 1–6): `resolve_author_entity()` consulta aliases para
todos os formatos antes do match exato, aceita somente um único alvo, trata
aliases inconsistentes como pendência segura e preserva abreviações pendentes
sem alias. Faltam a auditoria dos aliases existentes, a migração do índice
único global do `alias_name` e a atualização de `AUTHOR_DEDUPLICATION.md` se a
política mudar.

### 4. Documentar e preservar o lote explícito da curadoria

Separar a intenção da interface e do endpoint:

- “Mesclar” sem a opção de automação continua sendo uma operação local;
- “Resolver automaticamente para este autor no futuro” cria o alias de forma
  opcional e explícita;
- com essa opção, o sistema preserva o comportamento de resolver os demais
  vínculos pendentes associados ao mesmo autor temporário;
- nenhum lote é executado quando a opção está desmarcada.

Documentar também o lote opcional de **Criar Novo** e **Aprovar**:

- antes da confirmação, exibir a quantidade de vínculos pendentes que serão
  afetados;
- **Criar Novo** usa um novo autor canônico para todos os vínculos do lote;
- **Aprovar** preserva o autor atual e somente encerra as pendências;
- ambos são limitados ao mesmo autor provisório e não criam aliases.

### 5. Cobertura de testes e verificação

Adicionar testes em `backend/tests/utils/test_citation_parser.py` e testes de
endpoint conforme necessário para cobrir:

| Cenário | Resultado esperado |
|---|---|
| `CONTI, A.` sem alias e um candidato | Mantém `validation_need=True`. |
| `CONTI, A.` sem alias e vários candidatos | Mantém `validation_need=True`. |
| `CONTI, A.` com alias único para `CONTI, ALANA` | Retorna Alana e `validation_need=False`. |
| Nome completo com alias único | Continua automático. |
| Mesmo alias associado a mais de um autor (legado) | Nunca escolhe o primeiro silenciosamente. |
| Mesclar sem marcar automação | Resolve somente a referência atual e não cria alias. |
| Mesclar marcando automação | Cria alias e resolve as pendências do mesmo autor temporário. |
| Criar Novo em lote | Cria um autor, move e aprova somente as pendências do mesmo autor provisório; não cria alias. |
| Aprovar em lote | Aprova somente as pendências do mesmo autor provisório; não cria autor nem alias. |
| Nova referência posterior com o alias criado | É resolvida automaticamente. |
| Provisório órfão após Mesclar (com ou sem alias) | Removido de `canonical_authors`. |
| Provisório órfão após Criar Novo (individual ou lote) | Removido de `canonical_authors`. |
| Provisório com vínculos restantes após resolução | Mantido no banco. |
| Aprovar (`keep_current`) | Autor sempre mantido no banco. |

**Adicionado**: teste ponta a ponta em `backend/tests/test_citation_conflicts.py`
— a curadoria cria o alias via Mesclar com `auto_resolve_alias=True` e uma nova
referência com a mesma grafia abreviada é resolvida automaticamente; testes
cobrindo a remoção de provisórios órfãos (Mesclar sem alias, Criar Novo em
lote), a manutenção quando restam vínculos e o `keep_current`; e teste no
parser para o estado legado em que o alias vence o provisório órfão de mesmo
nome.

Executar os testes unitários do parser e os testes relevantes da API. Antes de
aplicar a migração na base de produção, gerar um relatório de aliases
duplicados e validar que o índice único pode ser criado sem perda de dados.

## Critério de conclusão da etapa 1

A etapa estará concluída quando a documentação e os testes refletirem a
política acima, aliases abreviados explícitos funcionarem de forma
determinística e nenhum lote ser executado sem a opção de automação, explícita
e visível ao usuário.

**Status: concluída** — critério atendido e suíte completa de testes passando
(94 testes em `backend/tests/`).

**Pendência registrada (fora do escopo desta etapa):** auditoria dos aliases
existentes na base de produção (relatório de `alias_name` duplicados entre
autores canônicos), validação e migração SQLite do índice único global de
`alias_name`. Até a migração, a resolução já é segura: alias aceito somente com
um único alvo; inconsistências viram pendência.
