import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from backend.utils.ai_handler import AIHandler
from backend.utils import ai_handler


class TestBatchTemporaryFiles(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.batch_tmp_dir = Path(self.temp_dir.name) / "tmp"
        self.handler = AIHandler.__new__(AIHandler)
        self.handler.model = "test-embedding-model"
        self.tmp_dir_patch = patch.object(ai_handler, "BATCH_TMP_DIR", self.batch_tmp_dir)
        self.tmp_dir_patch.start()

    def tearDown(self):
        self.tmp_dir_patch.stop()
        self.temp_dir.cleanup()

    def test_create_batch_file_uses_temp_directory(self):
        file_path = Path(
            self.handler.create_batch_file(
                [{"id": 12, "text": "texto de teste"}], "batch_input_test.jsonl"
            )
        )

        self.assertEqual(file_path, self.batch_tmp_dir / "batch_input_test.jsonl")
        self.assertTrue(file_path.exists())
        self.assertEqual(
            json.loads(file_path.read_text(encoding="utf-8")),
            {
                "custom_id": "pub_12",
                "method": "POST",
                "url": "/v1/embeddings",
                "body": {
                    "model": "test-embedding-model",
                    "input": "texto de teste",
                },
            },
        )

    def test_cleanup_batch_file_removes_existing_file(self):
        file_path = self.handler.get_batch_temp_path("batch_input_test.jsonl")
        file_path.write_text("{}", encoding="utf-8")

        self.handler.cleanup_batch_file(str(file_path))

        self.assertFalse(file_path.exists())

    def test_cleanup_batch_file_ignores_missing_file(self):
        file_path = self.handler.get_batch_temp_path("batch_input_missing.jsonl")

        self.handler.cleanup_batch_file(str(file_path))

        self.assertFalse(file_path.exists())

    def test_submitted_batch_reference_does_not_point_to_local_file(self):
        reference = self.handler.get_submitted_batch_reference(
            str(self.batch_tmp_dir / "batch_input_reduzido_test.jsonl")
        )

        self.assertEqual(
            reference, "submitted://batch_input_reduzido_test.jsonl"
        )
