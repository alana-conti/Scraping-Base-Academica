import sys
import os
import unittest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.database.models import Base, CanonicalAuthor, AuthorAlias, CitedReference
from backend.utils.citation_parser import (
    resolve_author_entity,
    resolve_authors_entities,
    find_similar_cited_reference,
)


class TestResolveAuthorEntity(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

        # Dados base (armazenados em UPPER, como o código normaliza)
        self.conti_alana = CanonicalAuthor(canonical_name="CONTI, ALANA")
        self.conti_amanda = CanonicalAuthor(canonical_name="CONTI, AMANDA")
        self.conti_alanne = CanonicalAuthor(canonical_name="CONTI, ALANNE")
        self.silva_joao = CanonicalAuthor(canonical_name="SILVA, JOAO")
        self.db.add_all(
            [self.conti_alana, self.conti_amanda, self.conti_alanne, self.silva_joao]
        )
        self.db.commit()

        # Alias (armazenados em UPPER)
        self.alias_conti_alana_clara = AuthorAlias(
            canonical_author_id=self.conti_alana.id,
            alias_name="CONTI, ALANA CLARA",
        )
        self.db.add(self.alias_conti_alana_clara)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    # ── Passo 0: Validação de input ──────────────────────────────

    def test_empty_input_none(self):
        result = resolve_author_entity(self.db, None)
        self.assertEqual(result, (None, False))

    def test_empty_input_blank(self):
        result = resolve_author_entity(self.db, "")
        self.assertEqual(result, (None, False))

    def test_empty_input_spaces(self):
        result = resolve_author_entity(self.db, "   ")
        self.assertEqual(result, (None, False))

    # ── Passo 1: Alias lookup ──────────────────────────────────

    def test_exact_canonical_match(self):
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, Alana")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    def test_exact_canonical_case_insensitive(self):
        # "conti, alana" (lowercase) deve casar com "CONTI, Alana" (upper)
        author_id, validation_need = resolve_author_entity(self.db, "conti, alana")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    # ── Passo 2: Match exato canônico ────────────────────────────

    def test_alias_resolved_when_abbreviated(self):
        # "CONTI, A." é abreviado, mas alias lookup NÃO é pulado →
        # resolve via alias, mesmo com vários candidatos canônicos
        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_alana.id,
            alias_name="CONTI, A.",
        ))
        self.db.commit()
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    def test_alias_abbreviated_lowercase(self):
        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_alana.id,
            alias_name="CONTI, A.",
        ))
        self.db.commit()
        author_id, validation_need = resolve_author_entity(self.db, "conti, a.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    def test_duplicate_alias_across_authors_rejected(self):
        # Unicidade global de alias_name (Etapa 1): o mesmo alias não pode
        # apontar para dois autores canônicos. O banco rejeita; a migração
        # aborta (fail-fast) se encontrar esse estado legado — ver auditoria
        # 'FLORIT, LUCIANO' → 884 + 4075.
        # O ramo defensivo `len(alias_targets) > 1 → pendência` permanece em
        # resolve_author_entity para bancos pré-migração.
        from sqlalchemy.exc import IntegrityError

        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_alana.id, alias_name="CONTI, A."))
        self.db.commit()
        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_amanda.id, alias_name="CONTI, A."))
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()
        # O primeiro alias continua resolvendo automaticamente
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    def test_alias_normalized_on_write(self):
        # @validates normaliza na escrita (Unicode-aware): mixed case, acento
        # minusculo e espacos nas bordas viram UPPER sem bordas — o UNIQUE
        # global passa a valer tambem para essas grafias.
        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_alana.id, alias_name="  conti, a. "))
        self.db.commit()
        stored = self.db.query(AuthorAlias).filter(
            AuthorAlias.canonical_author_id == self.conti_alana.id,
            AuthorAlias.alias_name == "CONTI, A.",
        ).one()
        self.assertEqual(stored.alias_name, "CONTI, A.")
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    def test_alias_case_variant_rejected_as_duplicate(self):
        # 'Conti, A.' apos normalizacao colide com 'CONTI, A.' existente —
        # rejeitado pela UNIQUE, nao pendente.
        from sqlalchemy.exc import IntegrityError

        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_alana.id, alias_name="CONTI, A."))
        self.db.commit()
        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_amanda.id, alias_name="Conti, A."))
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    def test_alias_accent_variant_rejected_as_duplicate(self):
        # Caso FLORIT: 'FELIX' vs 'FÉLIX' — o .upper() do Python dobra o
        # acento (o UPPER() do SQLite nao), entao a variante minuscula
        # colide com a ja existente.
        from sqlalchemy.exc import IntegrityError

        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_alana.id, alias_name="FLORIT, LUCIANO FÉLIX"))
        self.db.commit()
        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_amanda.id, alias_name="florit, luciano félix"))
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    def test_distinct_aliases_across_authors_allowed(self):
        self.db.add_all([
            AuthorAlias(canonical_author_id=self.conti_alana.id, alias_name="CONTI, A."),
            AuthorAlias(canonical_author_id=self.conti_amanda.id, alias_name="CONTI, AM."),
        ])
        self.db.commit()
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    def test_alias_wins_over_orphaned_provisional_canonical(self):
        # Estado legado: um canônico provisório órfão com o mesmo nome ainda
        # existe, mas o alias criado pela curadoria deve vencer o match exato.
        self.db.add(CanonicalAuthor(canonical_name="CONTI, A."))
        self.db.add(AuthorAlias(
            canonical_author_id=self.conti_alana.id,
            alias_name="CONTI, A.",
        ))
        self.db.commit()
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    def test_alias_resolved_when_full_name(self):
        # "CONTI, Alana Clara" é completo → alias lookup → resolve via alias
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, Alana Clara")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertFalse(validation_need)

    # ── Passo 3: Regex de iniciais ───────────────────────────────

    def test_regex_single_initial(self):
        import re

        pattern = r"^([A-Z\-\s]+),\s+([A-Z](?:\.\s*[A-Z])*\.?)$"
        m = re.match(pattern, "CONTI, A.")
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1).strip(), "CONTI")
        self.assertEqual(m.group(2), "A.")

    def test_regex_multi_initial(self):
        import re

        pattern = r"^([A-Z\-\s]+),\s+([A-Z](?:\.\s*[A-Z])*\.?)$"
        m = re.match(pattern, "CONTI, A. C.")
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1).strip(), "CONTI")
        self.assertEqual(m.group(2), "A. C.")

    def test_regex_triple_initial(self):
        import re

        pattern = r"^([A-Z\-\s]+),\s+([A-Z](?:\.\s*[A-Z])*\.?)$"
        m = re.match(pattern, "CONTI, A. C. M.")
        self.assertIsNotNone(m)
        self.assertEqual(m.group(2), "A. C. M.")

    def test_regex_no_match_without_comma(self):
        import re

        pattern = r"^([A-Z\-\s]+),\s+([A-Z](?:\.\s*[A-Z])*\.?)$"
        m = re.match(pattern, "SILVA JOAO")
        self.assertIsNone(m)

    def test_regex_no_match_lowercase(self):
        import re

        pattern = r"^([A-Z\-\s]+),\s+([A-Z](?:\.\s*[A-Z])*\.?)$"
        m = re.match(pattern, "SILVA, joao")
        self.assertIsNone(m)

    # ── Passo 3: 1 candidato ─────────────────────────────────────

    def test_single_candidate_single_initial(self):
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertTrue(validation_need)

    def test_single_candidate_multi_initial(self):
        # CONTI, A. C. → deve casar com CONTI, Alana (inicial A)
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A. C.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertTrue(validation_need)

    def test_single_candidate_multi_initial_short_canonical(self):
        # CONTI, A. C. → CONTI, Alana (só 1 prenome) → match pela inicial A
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A. C.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertTrue(validation_need)

    # ── Passo 3: N candidatos (conflito) ─────────────────────────

    def test_multiple_candidates_single_initial(self):
        # CONTI, A. → Alana (A) + Amanda (A) + Alanne (A) = 3 candidatos
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A.")
        self.assertIn(author_id, [self.conti_alana.id, self.conti_amanda.id, self.conti_alanne.id])
        self.assertTrue(validation_need)

    def test_multiple_candidates_multi_initial(self):
        # CONTI, A. C. → Alana (A) + Amanda (A) + Alanne (A) = 3 candidatos
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A. C.")
        self.assertIn(author_id, [self.conti_alana.id, self.conti_amanda.id, self.conti_alanne.id])
        self.assertTrue(validation_need)

    # ── Passo 3: 0 candidatos → cria novo ────────────────────────

    def test_no_candidates_creates_new(self):
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, Z.")
        self.assertIsNotNone(author_id)
        new_author = self.db.query(CanonicalAuthor).filter_by(canonical_name="CONTI, Z.").first()
        self.assertIsNotNone(new_author)
        self.assertEqual(new_author.id, author_id)
        self.assertFalse(validation_need)

    def test_no_candidates_multi_initial_creates_new(self):
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, Z. X.")
        self.assertIsNotNone(author_id)
        new_author = self.db.query(CanonicalAuthor).filter_by(canonical_name="CONTI, Z. X.").first()
        self.assertIsNotNone(new_author)
        self.assertFalse(validation_need)

    # ── Passo 4: Criação de novo autor ───────────────────────────

    def test_creates_new_author_full_name(self):
        author_id, validation_need = resolve_author_entity(self.db, "SILVA, João Pedro")
        self.assertIsNotNone(author_id)
        # Input é armazenado em UPPER: "SILVA, JOÃO PEDRO"
        new_author = self.db.query(CanonicalAuthor).filter_by(canonical_name="SILVA, JOÃO PEDRO").first()
        self.assertIsNotNone(new_author)
        self.assertEqual(new_author.id, author_id)
        self.assertFalse(validation_need)

    def test_creates_new_author_case_insensitive(self):
        # "silva, joao" (lowercase) deve casar com "SILVA, Joao" (upper)
        author_id, _ = resolve_author_entity(self.db, "silva, joao")
        self.assertEqual(author_id, self.silva_joao.id)

    def test_creates_new_abbreviated_no_match(self):
        author_id, validation_need = resolve_author_entity(self.db, "SILVA, A.")
        self.assertIsNotNone(author_id)
        new_author = self.db.query(CanonicalAuthor).filter_by(canonical_name="SILVA, A.").first()
        self.assertIsNotNone(new_author)
        self.assertFalse(validation_need)

    # ── Lógica de comparação de inicial ───────────────────────────

    def test_initial_comparison_first_letter_only(self):
        # "CONTI, A. C." → input_first_initial = "A" → compara com "A" de CONTI, Alana
        author_id, _ = resolve_author_entity(self.db, "CONTI, A. C.")
        self.assertEqual(author_id, self.conti_alana.id)

    def test_initial_comparison_no_match(self):
        # "CONTI, B." → inicial B não bata com nenhum (A, A, A)
        # Cria novo autor
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, B.")
        new_author = self.db.query(CanonicalAuthor).filter_by(canonical_name="CONTI, B.").first()
        self.assertIsNotNone(new_author)
        self.assertFalse(validation_need)

    # ── Normalização UPPER na criação ─────────────────────────────

    def test_new_author_stored_uppercase(self):
        # Input lowercase deve ser armazenado como UPPER
        author_id, _ = resolve_author_entity(self.db, "santos, maria")
        new_author = self.db.query(CanonicalAuthor).filter_by(canonical_name="SANTOS, MARIA").first()
        self.assertIsNotNone(new_author)
        self.assertEqual(new_author.id, author_id)

    def test_abbreviated_lowercase_resolves_correctly(self):
        # "conti, a." (lowercase) deve ser detectado como abreviado e resolver via Passo 3
        author_id, validation_need = resolve_author_entity(self.db, "conti, a.")
        self.assertEqual(author_id, self.conti_alana.id)
        self.assertTrue(validation_need)


class TestResolveAuthorsEntities(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

        self.conti_alana = CanonicalAuthor(canonical_name="CONTI, ALANA")
        self.conti_amanda = CanonicalAuthor(canonical_name="CONTI, AMANDA")
        self.conti_alanne = CanonicalAuthor(canonical_name="CONTI, ALANNE")
        self.silva_joao = CanonicalAuthor(canonical_name="SILVA, JOAO")
        self.db.add_all(
            [self.conti_alana, self.conti_amanda, self.conti_alanne, self.silva_joao]
        )
        self.db.commit()

        self.alias_conti_alana_clara = AuthorAlias(
            canonical_author_id=self.conti_alana.id,
            alias_name="CONTI, ALANA CLARA",
        )
        self.db.add(self.alias_conti_alana_clara)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_empty_list(self):
        ids, needs = resolve_authors_entities(self.db, [])
        self.assertEqual(ids, [])
        self.assertEqual(needs, [])

    def test_none_input(self):
        ids, needs = resolve_authors_entities(self.db, None)
        self.assertEqual(ids, [])
        self.assertEqual(needs, [])

    def test_empty_strings_filtered(self):
        ids, needs = resolve_authors_entities(self.db, ["", "  ", ""])
        self.assertEqual(ids, [])
        self.assertEqual(needs, [])

    def test_single_author_full_name(self):
        ids, needs = resolve_authors_entities(self.db, ["CONTI, ALANA"])
        self.assertEqual(ids, [self.conti_alana.id])
        self.assertEqual(needs, [0])

    def test_single_author_abbreviated_unambiguous(self):
        # CONTI, A. → 3 candidatos → ambíguo
        ids, needs = resolve_authors_entities(self.db, ["SILVA, JOAO"])
        self.assertEqual(ids, [self.silva_joao.id])
        self.assertEqual(needs, [0])

    def test_single_author_ambiguous(self):
        # CONTI, A. → 3 candidatos (ALANA, AMANDA, ALANNE) → ambíguo
        ids, needs = resolve_authors_entities(self.db, ["CONTI, A."])
        self.assertEqual(len(ids), 1)
        self.assertEqual(needs, [1])

    def test_multiple_authors(self):
        ids, needs = resolve_authors_entities(
            self.db, ["CONTI, ALANA", "SILVA, JOAO"]
        )
        self.assertEqual(ids, [self.conti_alana.id, self.silva_joao.id])
        self.assertEqual(needs, [0, 0])

    def test_mix_full_ambiguous_empty(self):
        ids, needs = resolve_authors_entities(
            self.db, ["CONTI, ALANA", "CONTI, A.", ""]
        )
        # CONTI, ALANA → id=1 (exato), CONTI, A. → id=1 (primeiro candidato, ambíguo)
        self.assertEqual(ids, [self.conti_alana.id, self.conti_alana.id])
        self.assertEqual(needs, [0, 1])


class TestFindSimilarCitedReference(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

        self.author1 = CanonicalAuthor(canonical_name="CONTI, ALANA")
        self.author2 = CanonicalAuthor(canonical_name="SILVA, JOAO")
        self.author3 = CanonicalAuthor(canonical_name="SANTOS, MARIA")
        self.db.add_all([self.author1, self.author2, self.author3])
        self.db.commit()

        self.ref1 = CitedReference(
            raw_text="CONTI, A. Metodologia de Pesquisa...",
            parsed_title="Metodologia de Pesquisa",
            parsed_year=2023,
        )
        self.db.add(self.ref1)
        self.db.commit()

        # Vincula autores via tabela associativa
        from backend.database.models import cited_reference_authors

        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=self.ref1.id,
                canonical_author_id=self.author1.id,
                ordem=1,
                validation_need=0,
            )
        )
        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=self.ref1.id,
                canonical_author_id=self.author2.id,
                ordem=2,
                validation_need=0,
            )
        )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    # --- Estratégia 1: Título + ano ---

    def test_title_year_match_exact(self):
        result = find_similar_cited_reference(
            self.db, [], "Metodologia de Pesquisa", 2023
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.id, self.ref1.id)

    def test_title_year_match_different_punctuation(self):
        result = find_similar_cited_reference(
            self.db, [], "Metodologia: de Pesquisa!", 2023
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.id, self.ref1.id)

    def test_title_match_year_mismatch(self):
        result = find_similar_cited_reference(
            self.db, [], "Metodologia de Pesquisa", 2024
        )
        self.assertIsNone(result)

    def test_year_match_title_mismatch(self):
        result = find_similar_cited_reference(
            self.db, [], "Outro Título Totalmente Diferente", 2023
        )
        self.assertIsNone(result)

    def test_title_none_year_provided(self):
        result = find_similar_cited_reference(self.db, [self.author1.id], None, 2023)
        self.assertIsNone(result)

    def test_year_none_title_provided(self):
        result = find_similar_cited_reference(
            self.db, [], "Metodologia de Pesquisa", None
        )
        self.assertIsNone(result)

    # --- Estratégia 2: Autores + ano (fallback) ---

    def test_author_set_match_with_year(self):
        result = find_similar_cited_reference(
            self.db,
            [self.author1.id, self.author2.id],
            None,
            2023,
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.id, self.ref1.id)

    def test_author_set_different_no_match(self):
        result = find_similar_cited_reference(
            self.db,
            [self.author1.id, self.author3.id],
            None,
            2023,
        )
        self.assertIsNone(result)

    def test_single_author_skips_strategy2(self):
        # Estratégia 2 exige 2+ autores
        result = find_similar_cited_reference(
            self.db, [self.author1.id], None, 2023
        )
        self.assertIsNone(result)

    def test_same_authors_year_mismatch(self):
        result = find_similar_cited_reference(
            self.db,
            [self.author1.id, self.author2.id],
            None,
            2024,
        )
        self.assertIsNone(result)

    def test_same_authors_both_years_none(self):
        # ref1.parsed_year=2023, input year=None → anos não combinam
        result = find_similar_cited_reference(
            self.db,
            [self.author1.id, self.author2.id],
            None,
            None,
        )
        self.assertIsNone(result)

    def test_ref_authors_none_in_bank(self):
        # Referência sem autores no banco
        ref_no_authors = CitedReference(
            raw_text="Sem autores",
            parsed_title="Ref Sem Autores",
            parsed_year=2022,
        )
        self.db.add(ref_no_authors)
        self.db.commit()
        result = find_similar_cited_reference(
            self.db,
            [self.author1.id, self.author2.id],
            None,
            2022,
        )
        self.assertIsNone(result)

    # --- Edge cases ---

    def test_empty_title_and_authors(self):
        result = find_similar_cited_reference(self.db, [], None, None)
        self.assertIsNone(result)

    def test_empty_db(self):
        self.db.delete(self.ref1)
        self.db.commit()
        result = find_similar_cited_reference(
            self.db, [], "Metodologia de Pesquisa", 2023
        )
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
