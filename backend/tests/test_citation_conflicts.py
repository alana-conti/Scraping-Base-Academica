import os
import sys
import unittest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.database.models import (
    AuthorAlias,
    Base,
    CanonicalAuthor,
    CitedReference,
    cited_reference_authors,
)
from backend.main import (
    ConflictResolutionPreviewDTO,
    ResolveConflictDTO,
    get_pending_conflicts,
    preview_conflict_resolution,
    resolve_conflict,
)
from backend.utils.citation_parser import resolve_author_entity


class TestCitationConflictsPagination(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def add_pending_reference(self, author, order=1, validation_need=1):
        reference = CitedReference(raw_text=f"Referência {author.id}")
        self.db.add(reference)
        self.db.flush()
        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=reference.id,
                canonical_author_id=author.id,
                ordem=order,
                validation_need=validation_need,
            )
        )
        return reference

    def test_returns_only_requested_page_with_stable_order_and_totals(self):
        authors = [
            CanonicalAuthor(canonical_name=f"SILVA{i:02d}, A")
            for i in range(30)
        ]
        self.db.add_all(authors)
        self.db.flush()
        references = [self.add_pending_reference(author) for author in authors]
        self.db.commit()

        first_page = get_pending_conflicts(skip=0, limit=25, db=self.db)
        second_page = get_pending_conflicts(skip=25, limit=25, db=self.db)
        empty_page = get_pending_conflicts(skip=30, limit=25, db=self.db)

        self.assertEqual(first_page["total"], 30)
        self.assertEqual(first_page["total_authors"], 30)
        self.assertEqual([item["id"] for item in first_page["items"]], [
            reference.id for reference in references[:25]
        ])
        self.assertEqual([item["id"] for item in second_page["items"]], [
            reference.id for reference in references[25:]
        ])
        self.assertEqual(empty_page["items"], [])
        self.assertEqual(empty_page["total"], 30)
        self.assertEqual(empty_page["total_authors"], 30)

    def test_keep_current_returns_remaining_totals(self):
        author = CanonicalAuthor(canonical_name="SILVA, ANA")
        self.db.add(author)
        self.db.flush()
        reference = self.add_pending_reference(author)
        self.db.commit()

        result = resolve_conflict(
            ResolveConflictDTO(
                reference_id=reference.id,
                author_id=author.id,
                action="keep_current",
            ),
            db=self.db,
        )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["total_authors"], 0)

    def test_auto_resolution_returns_totals_after_all_matching_links(self):
        pending_author = CanonicalAuthor(canonical_name="SILVA, A")
        candidate_author = CanonicalAuthor(canonical_name="SILVA, ANA")
        self.db.add_all([pending_author, candidate_author])
        self.db.flush()
        first_reference = self.add_pending_reference(pending_author)
        self.add_pending_reference(pending_author)
        self.db.commit()

        result = resolve_conflict(
            ResolveConflictDTO(
                reference_id=first_reference.id,
                author_id=pending_author.id,
                action="associate",
                candidate_author_id=candidate_author.id,
                auto_resolve_alias=True,
            ),
            db=self.db,
        )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["total_authors"], 0)

    def test_preview_counts_all_pending_links_for_the_provisional_author(self):
        provisional_author = CanonicalAuthor(canonical_name="SILVA, A")
        unrelated_author = CanonicalAuthor(canonical_name="SOUZA, B")
        self.db.add_all([provisional_author, unrelated_author])
        self.db.flush()
        first_reference = self.add_pending_reference(provisional_author)
        self.add_pending_reference(provisional_author)
        self.add_pending_reference(unrelated_author)
        self.db.commit()

        result = preview_conflict_resolution(
            ConflictResolutionPreviewDTO(
                reference_id=first_reference.id,
                author_id=provisional_author.id,
            ),
            db=self.db,
        )

        self.assertEqual(result["pending_links"], 2)

    def test_keep_current_in_batch_approves_only_pending_links_for_same_author(self):
        provisional_author = CanonicalAuthor(canonical_name="SILVA, A")
        unrelated_author = CanonicalAuthor(canonical_name="SOUZA, B")
        self.db.add_all([provisional_author, unrelated_author])
        self.db.flush()
        first_reference = self.add_pending_reference(provisional_author)
        second_reference = self.add_pending_reference(provisional_author)
        approved_reference = self.add_pending_reference(provisional_author, validation_need=0)
        unrelated_reference = self.add_pending_reference(unrelated_author)
        self.db.commit()

        result = resolve_conflict(
            ResolveConflictDTO(
                reference_id=first_reference.id,
                author_id=provisional_author.id,
                action="keep_current",
                apply_to_all_pending=True,
            ),
            db=self.db,
        )

        self.assertEqual(result["resolved_links"], 2)
        for reference in [first_reference, second_reference, approved_reference]:
            link = self.db.execute(
                select(cited_reference_authors).where(
                    cited_reference_authors.c.cited_reference_id == reference.id,
                    cited_reference_authors.c.canonical_author_id == provisional_author.id,
                )
            ).mappings().one()
            self.assertEqual(link["validation_need"], 0)

        unrelated_link = self.db.execute(
            select(cited_reference_authors).where(
                cited_reference_authors.c.cited_reference_id == unrelated_reference.id,
                cited_reference_authors.c.canonical_author_id == unrelated_author.id,
            )
        ).mappings().one()
        self.assertEqual(unrelated_link["validation_need"], 1)

    def test_create_new_in_batch_moves_pending_links_and_preserves_order(self):
        provisional_author = CanonicalAuthor(canonical_name="SILVA, A")
        unrelated_author = CanonicalAuthor(canonical_name="SOUZA, B")
        self.db.add_all([provisional_author, unrelated_author])
        self.db.flush()
        first_reference = self.add_pending_reference(provisional_author, order=1)
        second_reference = self.add_pending_reference(provisional_author, order=2)
        unrelated_reference = self.add_pending_reference(unrelated_author, order=3)
        self.db.commit()

        result = resolve_conflict(
            ResolveConflictDTO(
                reference_id=first_reference.id,
                author_id=provisional_author.id,
                action="create_new",
                new_author_name="SILVA, ANA PAULA",
                apply_to_all_pending=True,
            ),
            db=self.db,
        )

        new_author = self.db.query(CanonicalAuthor).filter_by(
            canonical_name="SILVA, ANA PAULA"
        ).one()
        self.assertEqual(result["resolved_links"], 2)
        for reference, expected_order in [(first_reference, 1), (second_reference, 2)]:
            link = self.db.execute(
                select(cited_reference_authors).where(
                    cited_reference_authors.c.cited_reference_id == reference.id,
                    cited_reference_authors.c.canonical_author_id == new_author.id,
                )
            ).mappings().one()
            self.assertEqual(link["ordem"], expected_order)
            self.assertEqual(link["validation_need"], 0)

        old_links = self.db.execute(
            select(cited_reference_authors).where(
                cited_reference_authors.c.canonical_author_id == provisional_author.id,
            )
        ).mappings().all()
        self.assertEqual(old_links, [])

        # Provisório órfão após o lote → removido do banco
        self.assertEqual(
            self.db.query(CanonicalAuthor).filter_by(id=provisional_author.id).count(), 0
        )

        unrelated_link = self.db.execute(
            select(cited_reference_authors).where(
                cited_reference_authors.c.cited_reference_id == unrelated_reference.id,
                cited_reference_authors.c.canonical_author_id == unrelated_author.id,
            )
        ).mappings().one()
        self.assertEqual(unrelated_link["validation_need"], 1)

    def test_create_new_rejects_existing_canonical_name(self):
        provisional_author = CanonicalAuthor(canonical_name="SILVA, A")
        existing_author = CanonicalAuthor(canonical_name="SILVA, ANA")
        self.db.add_all([provisional_author, existing_author])
        self.db.flush()
        reference = self.add_pending_reference(provisional_author)
        self.db.commit()

        with self.assertRaises(HTTPException) as context:
            resolve_conflict(
                ResolveConflictDTO(
                    reference_id=reference.id,
                    author_id=provisional_author.id,
                    action="create_new",
                    new_author_name="silva, ana",
                ),
                db=self.db,
            )

        self.assertEqual(context.exception.status_code, 409)
        self.assertIn("Use Mesclar", context.exception.detail)

    def test_new_reference_resolves_automatically_via_alias_created_by_curation(self):
        provisional_author = CanonicalAuthor(canonical_name="CONTI, A.")
        candidate_author = CanonicalAuthor(canonical_name="CONTI, ALANA")
        self.db.add_all([provisional_author, candidate_author])
        self.db.flush()
        reference = self.add_pending_reference(provisional_author)
        self.db.commit()

        result = resolve_conflict(
            ResolveConflictDTO(
                reference_id=reference.id,
                author_id=provisional_author.id,
                action="associate",
                candidate_author_id=candidate_author.id,
                auto_resolve_alias=True,
            ),
            db=self.db,
        )
        self.assertEqual(result["status"], "success")

        alias = self.db.query(AuthorAlias).filter_by(alias_name="CONTI, A.").one()
        self.assertEqual(alias.canonical_author_id, candidate_author.id)

        # O provisório ficou órfão (zero vínculos) e deve ser removido
        self.assertEqual(
            self.db.query(CanonicalAuthor).filter_by(id=provisional_author.id).count(), 0
        )

        # Nova referência com a mesma grafia chega depois: o alias criado pela
        # curadoria resolve automaticamente.
        author_id, validation_need = resolve_author_entity(self.db, "CONTI, A.")
        self.assertEqual(author_id, candidate_author.id)
        self.assertFalse(validation_need)

    def test_associate_without_alias_deletes_orphaned_provisional(self):
        provisional_author = CanonicalAuthor(canonical_name="CONTI, A.")
        candidate_author = CanonicalAuthor(canonical_name="CONTI, ALANA")
        self.db.add_all([provisional_author, candidate_author])
        self.db.flush()
        reference = self.add_pending_reference(provisional_author)
        self.db.commit()

        resolve_conflict(
            ResolveConflictDTO(
                reference_id=reference.id,
                author_id=provisional_author.id,
                action="associate",
                candidate_author_id=candidate_author.id,
            ),
            db=self.db,
        )

        self.assertEqual(
            self.db.query(CanonicalAuthor).filter_by(id=provisional_author.id).count(), 0
        )

    def test_associate_keeps_provisional_when_other_links_remain(self):
        provisional_author = CanonicalAuthor(canonical_name="CONTI, A.")
        candidate_author = CanonicalAuthor(canonical_name="CONTI, ALANA")
        self.db.add_all([provisional_author, candidate_author])
        self.db.flush()
        first_reference = self.add_pending_reference(provisional_author)
        self.add_pending_reference(provisional_author)
        self.db.commit()

        resolve_conflict(
            ResolveConflictDTO(
                reference_id=first_reference.id,
                author_id=provisional_author.id,
                action="associate",
                candidate_author_id=candidate_author.id,
            ),
            db=self.db,
        )

        # Ainda há um vínculo pendente para o provisório → não é órfão
        self.assertEqual(
            self.db.query(CanonicalAuthor).filter_by(id=provisional_author.id).count(), 1
        )

    def test_keep_current_keeps_provisional_author(self):
        provisional_author = CanonicalAuthor(canonical_name="CONTI, A.")
        self.db.add(provisional_author)
        self.db.flush()
        reference = self.add_pending_reference(provisional_author)
        self.db.commit()

        resolve_conflict(
            ResolveConflictDTO(
                reference_id=reference.id,
                author_id=provisional_author.id,
                action="keep_current",
            ),
            db=self.db,
        )

        # Aprovar mantém o autor → nunca é removido
        self.assertEqual(
            self.db.query(CanonicalAuthor).filter_by(id=provisional_author.id).count(), 1
        )


if __name__ == "__main__":
    unittest.main()
