import os
import sys
import unittest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import (
    Base,
    CanonicalAuthor,
    CitedReference,
    Publication,
    cited_reference_authors,
    publication_cited_references,
)
from backend.scripts.cleanup_duplicate_cited_references import (
    apply_automatic_cleanup,
    build_duplicate_report,
)


class TestCleanupDuplicateCitedReferences(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

        self.publication = Publication(titulo="Publicação", fonte_url="https://example.test")
        self.author = CanonicalAuthor(canonical_name="SILVA, MARIA")
        self.db.add_all([self.publication, self.author])
        self.db.commit()

        self.first_reference = CitedReference(
            publication_id=self.publication.id,
            raw_text="SILVA, M. Referência idêntica.",
            parsed_title="Referência Idêntica",
            parsed_year=2024,
        )
        self.duplicate_reference = CitedReference(
            publication_id=self.publication.id,
            raw_text="  silva, m.   referência idêntica.  ",
            parsed_title="Referência Idêntica",
            parsed_year=2024,
        )
        self.db.add_all([self.first_reference, self.duplicate_reference])
        self.db.flush()

        for reference in (self.first_reference, self.duplicate_reference):
            self.db.execute(
                publication_cited_references.insert().values(
                    publication_id=self.publication.id,
                    cited_reference_id=reference.id,
                )
            )
            self.db.execute(
                cited_reference_authors.insert().values(
                    cited_reference_id=reference.id,
                    canonical_author_id=self.author.id,
                    ordem=1,
                    validation_need=0,
                )
            )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_report_marks_exact_duplicate_as_safe(self):
        report = build_duplicate_report(self.db)

        self.assertEqual(report["summary"]["automatic_groups"], 1)
        self.assertEqual(report["summary"]["automatic_reference_rows_to_remove"], 1)
        group = report["automatic_groups"][0]
        self.assertEqual(group["keep_reference_id"], self.first_reference.id)
        self.assertEqual(group["duplicate_reference_ids"], [self.duplicate_reference.id])

    def test_apply_removes_duplicate_reference_and_its_author_link(self):
        report = build_duplicate_report(self.db)
        deleted = apply_automatic_cleanup(self.db, report)

        self.assertEqual(deleted, 1)
        self.assertIsNotNone(self.db.get(CitedReference, self.first_reference.id))
        self.assertIsNone(self.db.get(CitedReference, self.duplicate_reference.id))
        self.assertEqual(
            self.db.execute(
                cited_reference_authors.select().where(
                    cited_reference_authors.c.cited_reference_id == self.duplicate_reference.id
                )
            ).fetchall(),
            [],
        )
        self.assertIsNotNone(self.db.get(CanonicalAuthor, self.author.id))


if __name__ == "__main__":
    unittest.main()
