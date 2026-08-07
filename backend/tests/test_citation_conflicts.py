import os
import sys
import unittest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import (
    Base,
    CanonicalAuthor,
    CitedReference,
    cited_reference_authors,
)
from backend.main import ResolveConflictDTO, get_pending_conflicts, resolve_conflict


class TestCitationConflictsPagination(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def add_pending_reference(self, author):
        reference = CitedReference(raw_text=f"Referência {author.id}")
        self.db.add(reference)
        self.db.flush()
        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=reference.id,
                canonical_author_id=author.id,
                ordem=1,
                validation_need=1,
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


if __name__ == "__main__":
    unittest.main()
