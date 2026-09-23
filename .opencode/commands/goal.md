---
description: Persegue o objetivo iterativamente até completar, com plano e verificação
agent: build
---
Carregue a skill `goal` (skill tool, name: "goal") e execute-a contra o objetivo: $ARGUMENTS.

Se $ARGUMENTS estiver vazio, peça o objetivo uma vez e então inicie o loop.

Regras inegociáveis:
- Defina critério de DONE explícito antes de agir.
- Use todowrite (um in_progress por vez), verifique cada passo com execução real (pytest/lint/build conforme escopo) e só marque completed com evidência.
- Itere ante falhas (mínimo 2 alternativas) e só pare ao completar ou por bloqueio externo (secret, decisão, 3 falhas sem progresso).
