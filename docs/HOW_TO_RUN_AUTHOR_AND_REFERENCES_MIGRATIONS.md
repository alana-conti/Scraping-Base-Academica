# HOW TO RUN

Para executar as migrações de referencias e de autores, são necessários alguns passos.

**ATENÇÃO: já foram executados, e não precisa ser feito novamente! Está sendo mantido como registro caso necessário futuramente.**

## Passo a passo:

1 - Executar `scripts/migrate_cited_references.py` para criar nova tabela associativa de *publication_cited_references*
2 - Rodar SQL de deletar dados antigos (abaixo) para limpar referencias antigas / incompatíveis
3 - Executar `scripts/migrate_multi_author.py` para criar tabela de vinculo entre autores e referencias
4 - Rodar SQL de apagar colunas desnecessárias (abaixo)

## SQL de apagar referencias antigas

```
DELETE FROM author_aliases;
DELETE FROM sqlite_sequence WHERE name = 'author_aliases';
DELETE FROM canonical_authors;
DELETE FROM sqlite_sequence WHERE name = 'canonical_authors';
DELETE FROM cited_references;
DELETE FROM sqlite_sequence WHERE name = 'cited_references';
DELETE FROM publication_cited_references;
DELETE FROM sqlite_sequence WHERE name = 'publication_cited_references';
UPDATE publications SET status = 'REFERENCES_PARSING' WHERE status = 'REFERENCES_COMPLETED';
```

## SQL de apagar colunas desnecessárias de validação

```
ALTER TABLE canonical_authors DROP COLUMN validation_need;
ALTER TABLE cited_references DROP COLUMN validation_status;
```