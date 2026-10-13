---
name: start-task
description: Inicia uma tarefa isolada em git worktree a partir da branch ativa (cria branch local + worktree em .worktrees/<slug> com ambiente via links simbólicos, sem recriar venv/node_modules). Use quando o usuário disser /start-task, "iniciar tarefa", "nova tarefa" em worktree, ou pedir trabalho paralelo isolado.
---

# Start-task — Iniciar tarefa em worktree

Cria branch local + worktree com ambiente linkado. NUNCA recria `.venv` nem `node_modules`: ambos são compartilhados com o repo principal via link simbólico.

## 1. Resolver o slug

- Entrada: `$ARGUMENTS` ou mensagem do usuário (nome da tarefa, normalmente em português).
- Derivar slug: minúsculas, sem acentos, espaços → hífen. Ex.: "Corrigir notas CAPES" → `corrigir-notas-capes`.
- Se vazio ou ambíguo, pedir o nome uma vez e então prosseguir.
- Flags opcionais: `--db=copy|scratch` (default: sem DB — ver passo 5).

## 2. Guards (abortar antes de criar)

- `git status --porcelain` no repo principal deve estar limpo. Se dirty: abortar e sugerir `git stash` ou commit antes.
- Branch `<slug>` não pode existir: `git branch --list <slug>` deve retornar vazio.
- `.worktrees/<slug>` deve estar livre.
- Registrar a base: `git branch --show-current` + `git rev-parse HEAD`.

## 3. Criar branch + worktree

```bash
git branch <slug>
git worktree add .worktrees/<slug> <slug>
```

Branch estritamente local, sem push. Ponto de partida = HEAD atual (branch ativa).

## 4. Preparar ambiente (links simbólicos — NÃO recriar venv/npm)

Sintaxe default Linux/Mac, executada a partir da raiz do worktree (`.worktrees/<slug>`):

```bash
cd .worktrees/<slug>
ln -s ../../.venv .venv
ln -s ../../../frontend/node_modules frontend/node_modules
cp ../../.env .env
git config core.hooksPath .githooks
```

Em Windows, usar UMA das variantes abaixo (requer modo desenvolvedor ou terminal elevado para symlinks):

```powershell
# PowerShell:
New-Item -ItemType SymbolicLink -Path .venv -Target ..\..\.venv
New-Item -ItemType SymbolicLink -Path frontend\node_modules -Target ..\..\..\frontend\node_modules
Copy-Item ..\..\\.env .env
```

```cmd
:: CMD (elevado):
mklink /D .venv ..\..\.venv
mklink /D frontend\node_modules ..\..\..\frontend\node_modules
copy ..\..\\.env .env
```

Notas obrigatórias:

- Dependências são compartilhadas: `pip install` / `npm install` a partir do worktree escreve no `.venv` / `node_modules` original. Instalar dependências novas preferencialmente pelo repo principal.
- Ativação do venv linkado: Linux/Mac `source .venv/bin/activate`; Windows `.venv\Scripts\Activate.ps1` (resolve para o venv original).
- `.env` é CÓPIA, não link — permite `VITE_API_URL` e portas divergentes por worktree. Se a tarefa usar porta de backend não-padrão, criar `frontend/.env` no worktree com `VITE_API_URL=http://localhost:<porta-backend>`.
- `git config core.hooksPath .githooks` DEVE ser repetido em cada worktree (o `core.hooksPath` do repo principal não se propaga): sem isso o `pre-push` (pytest + lint/build) não roda no worktree. Em Windows o comando git é o mesmo (PowerShell ou CMD), executado na raiz do worktree.

## 5. Banco de dados (default: não copiar)

- Default: sem `academic_data.db` no worktree (~114 MB via LFS; vetores densos em `./chroma_db`, ~575 MB). Para testes de schema usar scratch: `DATABASE_URL="sqlite:///./academic_data.scratch.db" <venv>/alembic -c backend/alembic.ini upgrade head` (nunca commitar o scratch).
- `--db=copy`: `cp ../../academic_data.db ./academic_data.db` (custo ~114 MB + pull LFS; Linux/Mac; em Windows `copy ..\..\academic_data.db .\academic_data.db`).
- `--db=scratch`: como acima, via Alembic.

## 6. Portas (trabalho paralelo)

- Repo principal: backend `8001`, frontend `5173`. Worktree: deslocar +10 por tarefa (ex.: `8011`/`5181`):

```bash
python -m uvicorn backend.main:app --reload --port 8011
cd frontend && npm run dev -- --port 5181 --strictPort
```

- Docker: 1 stack por vez (`container_name` fixo no `docker-compose.yml`). Worktrees extras rodam no modo manual (uvicorn + vite).

## 7. Verificar e reportar

- `git worktree list` mostra o novo worktree.
- A partir do worktree: `../.venv/bin/python -c "import fastapi"` (Linux/Mac; em Windows `..\\.venv\\Scripts\\python -c "import fastapi"`) deve sair sem erro.
- Reportar curto e objetivo: path, branch, SHA da base, portas sugeridas, próximos comandos. Sem floreio.
