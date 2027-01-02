"""Test the optional local model. Set BLOODVECTOR_TEST_MODEL=1 to include the real download."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sdk/python/src"))
from bloodvector import AgentMemory, BloodVector, LocalEmbedding


class FakeEmbedding:
    model_id = "fake-v1"

    def __call__(self, text):
        return [1.0, float(len(text))]


class ProviderTests(unittest.TestCase):
    def test_missing_extra_names_the_install_command(self):
        with mock.patch.dict(sys.modules, {"model2vec": None}):
            with self.assertRaisesRegex(ImportError, r"install 'bloodvector\[semantic\]'"):
                LocalEmbedding()

    def test_callable_can_supply_its_model_id(self):
        with tempfile.TemporaryDirectory() as path, BloodVector(path) as db:
            key = AgentMemory("a", "u", db=db, embed=FakeEmbedding()).remember("hello")
            same = AgentMemory("a", "u", db=db, embed=FakeEmbedding(), model_id="fake-v1")
            self.assertEqual([h.memory_id for h in same.recall("hello")], [key])
            override = AgentMemory("a", "u", db=db, embed=FakeEmbedding(), model_id="fake-v2")
            self.assertEqual(override.recall("hello"), [])


@unittest.skipUnless(os.environ.get("BLOODVECTOR_TEST_MODEL"), "set BLOODVECTOR_TEST_MODEL=1")
class LocalModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.embed = LocalEmbedding()

    def test_recall_by_meaning_survives_reopening(self):
        with tempfile.TemporaryDirectory() as path:
            with AgentMemory("a", "u", path=path, embed=self.embed) as memory:
                for text in ("I cycle to work every day.", "My daughter is allergic to peanuts.",
                             "I adopted a golden retriever last month."):
                    memory.remember(text)
            with AgentMemory("a", "u", path=path, embed=self.embed) as memory:
                self.assertIn("cycle", memory.recall("How do I commute?")[0].text)
                self.assertIn("retriever", memory.recall("Do I have any pets?")[0].text)

    def test_cached_model_needs_no_network(self):
        with mock.patch("socket.socket.connect", side_effect=OSError("network used")):
            self.assertEqual(LocalEmbedding()("hello"), self.embed("hello"))

    def test_long_text_is_not_truncated(self):
        text = "bicycle " * 600
        self.assertNotEqual(self.embed(text), self.embed(text + "piano " * 600))

    def test_unrecognized_text(self):
        with self.assertRaisesRegex(ValueError, "does not recognize"):
            self.embed("\U0001f389")


if __name__ == "__main__":
    unittest.main()
