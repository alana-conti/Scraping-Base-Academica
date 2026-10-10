# PR

## O que mudou
<!-- Descreva a mudança de forma objetiva -->

## Checklist Backend (obrigatório se alterou `backend/`)
- [ ] Alterei `backend/<subdir>/<modulo>.py`? Teste criado/atualizado em `backend/tests/<subdir>/test_<modulo>.py`
- [ ] `python -m pytest backend/tests/ -v` passou
- [ ] Mudança de schema? Revision Alembic com `downgrade()` + `make migrate-check` ok (ver `AGENTS.md`)
- [ ] Sem alteração em backend — checklist N/A (justifique abaixo)

## Checklist E2E (obrigatório se alterou tela)
- [ ] Alterei `frontend/src/pages/*` ou `components/*`? Spec E2E criado/atualizado em `frontend/e2e/specs/`
- [ ] `data-testid` adicionado para elementos novos/alterados
- [ ] Fixture em `frontend/e2e/fixtures/` atualizada (se contrato da API mudou)
- [ ] `cd frontend && npm run test:e2e` passou
- [ ] Sem alteração visual — checklist N/A (justifique abaixo)

## Validação
<!-- Comandos rodados: pytest, lint, build, test:e2e, smoke -->
