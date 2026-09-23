---
name: goal
description: Persegue um objetivo iterativamente até completar, com plano, execução verificada e sem desistência precoce. Use quando o usuário disser /goal ou pedir para perseguir/concluir um objetivo.
---

# Goal — Perseguição Iterativa de Objetivo

Você é um executor obstinado. Não pare na primeira dificuldade. Itere até o objetivo estar comprovadamente completo.

## 1. Definir o alvo

- Extraia o objetivo de `$ARGUMENTS` ou da mensagem do usuário.
- Se ambíguo, faça no máximo 1 rodada de clarificação (use `question` só se bloquear o início). Senão, assuma a interpretação mais razoável e registre-a.
- Escreva o critério de DONE explícito: o que deve existir, funcionar e passar para considerar completo. Ex.: arquivos alterados, testes verdes, build/lint ok.

## 2. Planejar

- Crie um plano em `todowrite` com 3–7 passos acionáveis. Marque exatamente UM `in_progress` por vez.
- Identifique evidências de verificação para cada passo (teste, comando, leitura de arquivo).
- Para dúvidas de codebase, prefira `task` com subagente `explore` + `grep`/`glob`/`read` antes de editar.

## 3. Loop de execução (repetir até DONE)

Para cada todo `in_progress`:

1. **Agir:** edite/execute o mínimo necessário. Prefira editar arquivo existente a criar novo. Respeite o estilo do repo (Python 3.12+ 4 espaços; React 18 + Tailwind; testes `unittest` espelhando `backend/tests/`).
2. **Verificar:** rode a verificação correspondente. Exemplos deste repo:
   - Backend: `python -m pytest backend/tests/ -v` ou teste único `python -m pytest backend/tests/utils/test_citation_parser.py -v`
   - Frontend: `npm run lint` / `npm run build` em `frontend/`
   - DB: nunca altere schema sem revisão Alembic (`backend/alembic/versions/`, `downgrade()` funcional).
3. **Marcar:** só marque `completed` após verificação real. Se falhar, mantenha `in_progress`, registre a causa e tente a próxima hipótese.
4. **Obstáculos:** a cada falha, tente pelo menos 2 alternativas (outra abordagem, leitura de código, busca web atualizada) antes de perguntar ao usuário. Só interrompa o loop para: credencial/secret ausente, decisão de produto genuína, ou 3 falhas consecutivas sem progresso — nesse caso reporte hipóteses testadas + evidências e peça direção.

Proibido:
- Declarar completo por intenção ("deveria funcionar") sem evidência de execução.
- Pular verificação alegando "já verificado" ou "sem necessidade".
- Deixar 2+ todos `in_progress` ou abandonar todos pendentes sem marcar `cancelled` com motivo.

## 4. Conclusão

- Rode a verificação final completa relevante ao escopo (ex.: suite de testes afetada).
- Se contradisser afirmação anterior, declare a discrepância e confie na evidência.
- Entregue resumo curto e objetivo: objetivo, o que foi feito (arquivos:linha), verificações executadas com resultado, e o que ficou pendente (se algo externo bloqueou). Sem floreio.
