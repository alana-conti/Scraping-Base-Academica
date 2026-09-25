---
name: close-task
description: Encerra tarefa em worktree (mergeia a branch da tarefa em main ou na base indicada, remove o worktree e apaga a branch). Use quando o usuário disser /close-task, "fechar tarefa", "finalizar tarefa", "concluir tarefa" ou pedir para mergear um worktree de volta.
---

# Close-task — Fechar tarefa e mergear

Mergeia a branch da tarefa no destino, remove o worktree e apaga a branch. Sem push automático.

## 1. Resolver slug e destino

- Entrada `$ARGUMENTS`: `<slug>`, opcionalmente com `--base <branch>`.
- Se vazio e o cwd estiver dentro de `.worktrees/<slug>`, inferir o slug do path. Senão, pedir uma vez.
- Destino default: `main`. Com `--base`, o destino é a branch indicada.
- Worktree esperado: `.worktrees/<slug>`; branch: `<slug>` (`git worktree list` confirma o vínculo).

## 2. Guards (abortar antes do merge)

- Worktree limpo: `git -C .worktrees/<slug> status --porcelain` deve estar vazio, IGNORANDO os artefatos de setup do `start-task` (`.venv`, `frontend/node_modules`, `.env`, `academic_data.db*`, `academic_data.scratch.db*`). Se houver outros arquivos modified/untracked: abortar (pedir `git add` + commit, stash, ou mover os arquivos para fora antes).
- Exibir `git log <dest>..<slug> --oneline` para revisão do que será mergeado. Se o diff incluir commits da base que não pertencem à tarefa (tarefa criada sobre feature branch), avisar e confirmar antes de prosseguir.
- `academic_data.db` (LFS, binário) nunca se mergeia: se a tarefa tocou o `.db`, um lado vence — regenerar a partir do destino, não resolver como texto.
- Se a tarefa alterou `backend/alembic/versions/`: exigir `make migrate-check` verde antes do merge (single head, DB carimbado).
- Rodar a verificação do escopo: suite de testes afetada (`python -m pytest backend/tests/ -v` ou arquivo específico) e `npm run lint` em `frontend/` se o frontend mudou. Só prosseguir com verde.

## 3. Merge

```bash
git checkout <dest>
git merge --no-ff <slug> -m "<assunto curto>"
```

Assunto curto e objetivo (≤72 chars, português, 1 assunto) — ver convenção de Commits em `AGENTS.md`. Se o remoto de `<dest>` estiver à frente, tentar `git pull --ff-only` antes; se falhar, seguir com o merge local e avisar no relatório.

## 4. Limpeza

```bash
# remover artefatos de setup do start-task (rm em symlink remove só o link — seguro):
rm .worktrees/<slug>/.venv .worktrees/<slug>/frontend/node_modules .worktrees/<slug>/.env
rm -f .worktrees/<slug>/academic_data.db* .worktrees/<slug>/academic_data.scratch.db*
git worktree remove .worktrees/<slug>
git branch -d <slug>
git worktree prune
```

- Usar `-D` na branch só se o merge foi conferido e restarem commits intencionalmente descartados.
- `git worktree remove` sem `--force` recusa worktrees com arquivos untracked — por isso os artefatos de setup são removidos antes. `--force` no `remove` só com confirmação, nunca por default.

## 5. Verificar e reportar

- `git worktree list` sem o worktree; `git branch --list <slug>` vazio; `git log --oneline -3 <dest>` mostra o merge.
- Sem push automático: sugerir `git push origin <dest>`.
- Reportar curto e objetivo: SHA do merge, branch removida, worktree removido, push pendente (se houver). Sem floreio.
