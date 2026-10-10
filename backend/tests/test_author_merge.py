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
    Publication,
    cited_reference_authors,
    publication_cited_references,
)
from backend.main import (
    AuthorMergeDTO,
    list_canonical_authors,
    merge_canonical_authors,
    merge_preview_authors,
)


class TestListCanonicalAuthors(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_lists_with_counts_aliases_and_search(self):
        keep = CanonicalAuthor(canonical_name="SILVA, JOAO")
        other = CanonicalAuthor(canonical_name="SOUZA, MARIA")
        self.db.add_all([keep, other])
        self.db.flush()
        self.db.add(AuthorAlias(canonical_author_id=keep.id, alias_name="SILVA, J."))
        ref = CitedReference(raw_text="ref 1")
        self.db.add(ref)
        self.db.flush()
        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=ref.id,
                canonical_author_id=keep.id,
                ordem=1,
                validation_need=1,
            )
        )
        self.db.commit()

        page = list_canonical_authors(search=None, skip=0, limit=50, db=self.db)
        self.assertEqual(page["total"], 2)
        by_id = {item["id"]: item for item in page["items"]}
        self.assertEqual(by_id[keep.id]["n_references"], 1)
        self.assertEqual(by_id[keep.id]["n_pending"], 1)
        self.assertEqual(
            [a["alias_name"] for a in by_id[keep.id]["aliases"]], ["SILVA, J."]
        )
        self.assertEqual(by_id[other.id]["n_references"], 0)

        filtered = list_canonical_authors(search="souza", skip=0, limit=50, db=self.db)
        self.assertEqual(filtered["total"], 1)
        self.assertEqual(filtered["items"][0]["canonical_name"], "SOUZA, MARIA")


class TestMergeCanonicalAuthors(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def add_link(self, ref, author, order=1, validation_need=0):
        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=ref.id,
                canonical_author_id=author.id,
                ordem=order,
                validation_need=validation_need,
            )
        )

    def test_merge_moves_links_absorbs_aliases_and_creates_alias(self):
        keep = CanonicalAuthor(canonical_name="CONTI, ALANA")
        merged = CanonicalAuthor(canonical_name="CONTI, A.")
        self.db.add_all([keep, merged])
        self.db.flush()
        self.db.add(AuthorAlias(canonical_author_id=merged.id, alias_name="CONTI, A. C."))
        ref1 = CitedReference(raw_text="ref 1")
        ref2 = CitedReference(raw_text="ref 2")
        self.db.add_all([ref1, ref2])
        self.db.flush()
        self.add_link(ref1, merged, order=1, validation_need=1)
        self.add_link(ref2, merged, order=2, validation_need=0)
        self.db.commit()

        res = merge_canonical_authors(
            AuthorMergeDTO(keep_id=keep.id, merge_id=merged.id, create_alias=True),
            db=self.db,
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["moved_links"], 2)
        self.assertEqual(res["moved_aliases"], 1)
        self.assertTrue(res["created_alias"])

        self.assertIsNone(
            self.db.query(CanonicalAuthor).filter_by(id=merged.id).first()
        )
        keep_links = self.db.execute(
            select(cited_reference_authors).where(
                cited_reference_authors.c.canonical_author_id == keep.id
            )
        ).mappings().all()
        self.assertEqual(len(keep_links), 2)
        alias_names = {
            a.alias_name
            for a in self.db.query(AuthorAlias)
            .filter_by(canonical_author_id=keep.id)
            .all()
        }
        self.assertEqual(alias_names, {"CONTI, A. C.", "CONTI, A."})

    def test_merge_without_create_alias(self):
        keep = CanonicalAuthor(canonical_name="SILVA, JOAO")
        merged = CanonicalAuthor(canonical_name="SILVA, J.")
        self.db.add_all([keep, merged])
        self.db.commit()

        res = merge_canonical_authors(
            AuthorMergeDTO(keep_id=keep.id, merge_id=merged.id, create_alias=False),
            db=self.db,
        )
        self.assertFalse(res["created_alias"])
        self.assertEqual(
            self.db.query(AuthorAlias).filter_by(canonical_author_id=keep.id).count(),
            0,
        )

    def test_merge_deduplicates_same_reference_link(self):
        keep = CanonicalAuthor(canonical_name="SILVA, JOAO")
        merged = CanonicalAuthor(canonical_name="SILVA, J.")
        self.db.add_all([keep, merged])
        self.db.flush()
        ref = CitedReference(raw_text="ref 1")
        self.db.add(ref)
        self.db.flush()
        self.add_link(ref, keep, validation_need=0)
        self.add_link(ref, merged, validation_need=1)
        self.db.commit()

        res = merge_canonical_authors(
            AuthorMergeDTO(keep_id=keep.id, merge_id=merged.id, create_alias=False),
            db=self.db,
        )
        self.assertEqual(res["moved_links"], 1)
        links = self.db.execute(
            select(cited_reference_authors).where(
                cited_reference_authors.c.cited_reference_id == ref.id
            )
        ).mappings().all()
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["validation_need"], 0)

    def test_merge_same_id_raises_400(self):
        author = CanonicalAuthor(canonical_name="SILVA, JOAO")
        self.db.add(author)
        self.db.commit()
        with self.assertRaises(HTTPException) as ctx:
            merge_canonical_authors(
                AuthorMergeDTO(keep_id=author.id, merge_id=author.id),
                db=self.db,
            )
        self.assertEqual(ctx.exception.status_code, 400)

    def test_merge_missing_author_raises_404(self):
        author = CanonicalAuthor(canonical_name="SILVA, JOAO")
        self.db.add(author)
        self.db.commit()
        with self.assertRaises(HTTPException) as ctx:
            merge_canonical_authors(
                AuthorMergeDTO(keep_id=author.id, merge_id=999999),
                db=self.db,
            )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_merge_distinct_openalex_ids_raises_409(self):
        keep = CanonicalAuthor(
            canonical_name="SILVA, JOAO", openalex_author_id="https://openalex.org/A1"
        )
        merged = CanonicalAuthor(
            canonical_name="SILVA, J.", openalex_author_id="https://openalex.org/A2"
        )
        self.db.add_all([keep, merged])
        self.db.commit()
        with self.assertRaises(HTTPException) as ctx:
            merge_canonical_authors(
                AuthorMergeDTO(keep_id=keep.id, merge_id=merged.id),
                db=self.db,
            )
        self.assertEqual(ctx.exception.status_code, 409)


class TestMergePreviewAuthors(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def add_link(self, ref, author, order=1, validation_need=0):
        self.db.execute(
            cited_reference_authors.insert().values(
                cited_reference_id=ref.id,
                canonical_author_id=author.id,
                ordem=order,
                validation_need=validation_need,
            )
        )

    def add_publication(self, titulo):
        pub = Publication(titulo=titulo, fonte_url="http://example.com/x")
        self.db.add(pub)
        self.db.flush()
        return pub

    def test_preview_counts_links_publications_aliases_and_overlap(self):
        keep = CanonicalAuthor(canonical_name="SILVA, JOAO")
        item = CanonicalAuthor(canonical_name="SILVA, J.")
        self.db.add_all([keep, item])
        self.db.flush()
        self.db.add(AuthorAlias(canonical_author_id=item.id, alias_name="SILVA, JOTA"))
        pub1 = self.add_publication("tese 1")
        pub2 = self.add_publication("tese 2")
        # ref direta (publication_id) + ref via tabela associativa
        ref1 = CitedReference(raw_text="ref 1", publication_id=pub1.id)
        ref2 = CitedReference(raw_text="ref 2")
        ref3 = CitedReference(raw_text="ref 3", publication_id=pub2.id)
        self.db.add_all([ref1, ref2, ref3])
        self.db.flush()
        self.db.execute(
            publication_cited_references.insert().values(
                publication_id=pub2.id, cited_reference_id=ref2.id
            )
        )
        self.add_link(ref1, item)
        self.add_link(ref2, item)
        self.add_link(ref3, item)
        self.add_link(ref3, keep)  # overlap: mesma ref nos dois
        self.db.commit()

        res = merge_preview_authors(
            keep_id=keep.id, merge_ids=str(item.id), db=self.db
        )
        self.assertEqual(res["keep"]["id"], keep.id)
        self.assertEqual(len(res["items"]), 1)
        got = res["items"][0]
        self.assertEqual(got["n_links"], 3)
        self.assertEqual(got["n_publications"], 2)
        self.assertEqual(got["n_aliases"], 1)
        self.assertEqual(got["n_overlap"], 1)
        self.assertEqual(got["alias_status"], "ok")
        self.assertFalse(got["openalex_conflict"])
        self.assertEqual(res["totals"]["n_items"], 1)
        self.assertEqual(res["totals"]["n_links"], 3)
        self.assertEqual(res["totals"]["n_publications"], 2)

    def test_preview_flags_alias_taken_and_openalex_conflict(self):
        keep = CanonicalAuthor(
            canonical_name="SILVA, JOAO", openalex_author_id="https://openalex.org/A1"
        )
        item = CanonicalAuthor(
            canonical_name="SILVA, J.", openalex_author_id="https://openalex.org/A2"
        )
        other = CanonicalAuthor(canonical_name="SOUZA, MARIA")
        self.db.add_all([keep, item, other])
        self.db.flush()
        self.db.add(
            AuthorAlias(canonical_author_id=other.id, alias_name="SILVA, J.")
        )
        self.db.commit()

        res = merge_preview_authors(
            keep_id=keep.id, merge_ids=str(item.id), db=self.db
        )
        got = res["items"][0]
        self.assertEqual(got["alias_status"], "taken_by_other")
        self.assertTrue(got["openalex_conflict"])

    def test_preview_alias_already_on_keep(self):
        keep = CanonicalAuthor(canonical_name="SILVA, JOAO")
        item = CanonicalAuthor(canonical_name="SILVA, J.")
        self.db.add_all([keep, item])
        self.db.flush()
        self.db.add(
            AuthorAlias(canonical_author_id=keep.id, alias_name="SILVA, J.")
        )
        self.db.commit()

        res = merge_preview_authors(
            keep_id=keep.id, merge_ids=str(item.id), db=self.db
        )
        self.assertEqual(res["items"][0]["alias_status"], "already_exists")

    def test_preview_ignores_keep_id_and_rejects_empty(self):
        keep = CanonicalAuthor(canonical_name="SILVA, JOAO")
        item = CanonicalAuthor(canonical_name="SILVA, J.")
        self.db.add_all([keep, item])
        self.db.commit()

        res = merge_preview_authors(
            keep_id=keep.id, merge_ids=f"{keep.id},{item.id},{item.id}", db=self.db
        )
        self.assertEqual([i["id"] for i in res["items"]], [item.id])

        with self.assertRaises(HTTPException) as ctx:
            merge_preview_authors(keep_id=keep.id, merge_ids=str(keep.id), db=self.db)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_preview_missing_author_raises_404(self):
        keep = CanonicalAuthor(canonical_name="SILVA, JOAO")
        self.db.add(keep)
        self.db.commit()
        with self.assertRaises(HTTPException) as ctx:
            merge_preview_authors(keep_id=keep.id, merge_ids="999999", db=self.db)
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
