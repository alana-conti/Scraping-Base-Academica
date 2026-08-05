import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.models import (
    Base,
    BatchJob,
    CanonicalAuthor,
    CitedReference,
    Publication,
    publication_cited_references,
)
from backend.utils import citation_parser


class FakeOpenAIBatch:
    status = "completed"
    output_file_id = "output-file"


class FakeClient:
    class batches:
        @staticmethod
        def retrieve(batch_id):
            return FakeOpenAIBatch()


class FakeAIHandler:
    results = []

    def __init__(self):
        self.client = FakeClient()

    def get_batch_results(self, output_file_id):
        return self.results


def batch_result(publication_id: int, references: list) -> str:
    return json.dumps(
        {
            "custom_id": f"citparse_{publication_id}_p1",
            "response": {
                "body": {
                    "choices": [
                        {"message": {"content": json.dumps({"references": references})}}
                    ]
                }
            },
        }
    )


class TestCitationCollection(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False)
        self.db = self.Session()
        self.publication = Publication(
            titulo="Publicação", fonte_url="https://example.test", status="REFERENCES_PARSING"
        )
        self.db.add(self.publication)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def create_completed_job(self):
        job = BatchJob(
            job_type="citation_parsing",
            openai_batch_id="batch-test",
            status="completed",
        )
        self.db.add(job)
        self.db.commit()
        return job

    def test_collection_is_idempotent_for_same_job(self):
        job = self.create_completed_job()
        FakeAIHandler.results = [
            batch_result(
                self.publication.id,
                [
                    {
                        "raw_text": "SILVA, MARIA. Referência de teste suficientemente longa.",
                        "authors": ["SILVA, MARIA"],
                        "title": "Referência de teste",
                        "year": 2024,
                        "type": "Livro",
                        "university": None,
                    }
                ],
            )
        ]

        with patch.object(citation_parser, "AIHandler", FakeAIHandler):
            first = citation_parser.collect_citation_parsing_pipeline(self.db, job.id)
            second = citation_parser.collect_citation_parsing_pipeline(self.db, job.id)

        self.assertEqual(first["status"], "success")
        self.assertEqual(second["status"], "info")
        self.assertEqual(self.db.query(CitedReference).count(), 1)
        self.assertEqual(self.db.query(CanonicalAuthor).count(), 1)
        self.assertEqual(
            self.db.execute(publication_cited_references.select()).fetchall().__len__(), 1
        )
        self.assertEqual(self.db.get(BatchJob, job.id).status, "collected")

    def test_error_rolls_back_reference_and_new_author(self):
        job = self.create_completed_job()
        FakeAIHandler.results = [
            batch_result(
                self.publication.id,
                [
                    {
                        "raw_text": "SILVA, MARIA. Referência de teste suficientemente longa.",
                        "authors": ["SILVA, MARIA"],
                        "title": "Referência de teste",
                        "year": 2024,
                        "type": "Livro",
                        "university": None,
                    }
                ],
            ),
            json.dumps({"custom_id": "invalido", "response": {}}),
        ]

        with patch.object(citation_parser, "AIHandler", FakeAIHandler):
            result = citation_parser.collect_citation_parsing_pipeline(self.db, job.id)

        self.assertEqual(result["status"], "error")
        self.assertEqual(self.db.query(CitedReference).count(), 0)
        self.assertEqual(self.db.query(CanonicalAuthor).count(), 0)
        self.assertEqual(self.db.get(Publication, self.publication.id).status, "REFERENCES_PARSING")
        self.assertEqual(self.db.get(BatchJob, job.id).status, "completed")

    def test_link_helper_creates_one_link_only(self):
        reference = CitedReference(
            publication_id=self.publication.id,
            raw_text="Referência existente suficientemente longa.",
        )
        self.db.add(reference)
        self.db.commit()

        self.assertTrue(
            citation_parser.link_publication_to_cited_reference(
                self.db, self.publication.id, reference.id
            )
        )
        self.assertFalse(
            citation_parser.link_publication_to_cited_reference(
                self.db, self.publication.id, reference.id
            )
        )
        self.db.commit()
        self.assertEqual(self.db.execute(publication_cited_references.select()).fetchall().__len__(), 1)

    def test_raw_text_reuses_global_reference_without_creating_incoming_author(self):
        second_publication = Publication(
            titulo="Outra publica\u00e7\u00e3o",
            fonte_url="https://example.test/2",
            status="REFERENCES_PARSING",
        )
        existing_author = CanonicalAuthor(canonical_name="SILVA, MARIA")
        existing_reference = CitedReference(
            publication_id=self.publication.id,
            raw_text="SILVA, MARIA. Refer\u00eancia de teste suficientemente longa.",
            parsed_title="Refer\u00eancia original",
            parsed_year=2024,
            publication_type="Livro",
        )
        self.db.add_all([second_publication, existing_author, existing_reference])
        self.db.flush()
        self.db.execute(
            publication_cited_references.insert().values(
                publication_id=self.publication.id,
                cited_reference_id=existing_reference.id,
            )
        )
        self.db.commit()
        job = self.create_completed_job()

        FakeAIHandler.results = [
            batch_result(
                second_publication.id,
                [
                    {
                        "raw_text": "  silva, maria.  refer\u00eancia de teste suficientemente longa. ",
                        "authors": ["SOUZA, JOSE"],
                        "title": "Refer\u00eancia divergente",
                        "year": 2024,
                        "type": "Artigo de Peri\u00f3dico",
                        "university": None,
                    }
                ],
            )
        ]

        with patch.object(citation_parser, "AIHandler", FakeAIHandler):
            result = citation_parser.collect_citation_parsing_pipeline(self.db, job.id)

        self.assertEqual(result["status"], "success")
        self.assertEqual(self.db.query(CitedReference).count(), 1)
        self.assertEqual(self.db.query(CanonicalAuthor).count(), 1)
        self.assertEqual(
            self.db.execute(publication_cited_references.select()).fetchall().__len__(), 2
        )


if __name__ == "__main__":
    unittest.main()
