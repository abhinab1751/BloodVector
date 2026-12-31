"""Exercise the Python memory API against a real Blood worker."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sdk/python/src"))
from bloodvector import AgentMemory, BloodVector, BloodVectorError


class MemoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = directory.name
        self.now = 1000.0
        self.db = self.open()
        self.addCleanup(self.db.close)

    def open(self):
        return BloodVector(self.path, clock=lambda: self.now)

    def memory(self, agent="assistant", user="alex", **kwargs):
        return AgentMemory(agent, user, db=self.db, **kwargs)

    def test_isolation_and_forget(self):
        first = self.memory("a:b", "c")
        key = first.remember("private note")
        for other in (self.memory("a", "b:c"), self.memory("a:b", "d"), self.memory("x", "c")):
            self.assertEqual(other.recall("note"), [])
            self.assertFalse(other.forget(key))
        self.assertEqual(first.recall("note")[0].memory_id, key)
        self.assertTrue(first.forget(key))
        self.assertFalse(first.forget(key))
        self.assertEqual(first.recall("note"), [])

    def test_checkpoint_and_replay(self):
        self.db.create_collection("assistant", 1)
        self.db.insert("assistant", "id", [1])
        m = self.memory()
        old = m.remember("remove")
        key = m.remember("猫\ncoffee", importance=0.9, metadata={"place": "東京"}, ttl_seconds=30)
        self.db.checkpoint()
        m.forget(old)
        m.remember("new")
        self.db.close()
        with self.open() as db:
            with AgentMemory("assistant", "alex", db=db) as reopened:
                hits = reopened.recall("coffee")
                self.assertEqual([h.text for h in hits], ["猫\ncoffee", "new"])
                self.assertEqual(hits[0].memory_id, key)
                self.assertEqual(hits[0].expires_at, 1030.0)
                self.assertEqual(hits[0].metadata, {"place": "東京"})
                self.assertEqual(hits[0].importance, 0.9)
            self.assertEqual(db.get("assistant", "id"), [1])

    def test_checkpoint_removes_expired_memories_from_disk(self):
        wal = Path(self.path, "vectors.wal")
        m = self.memory()
        abandoned = self.memory(user="gone")
        dead = [m.remember(f"expired secret {i}", ttl_seconds=2) for i in range(20)]
        dead_abandoned = abandoned.remember("abandoned secret", ttl_seconds=2)
        later = m.remember("later", ttl_seconds=2.001)
        forever = m.remember("forever")
        self.now += 1.999
        self.db.checkpoint()
        self.assertEqual(wal.read_bytes().count(b"secret"), 21)  # Not due yet
        before = wal.stat().st_size
        self.now += 0.001
        self.assertEqual(len(m.recall("secret", top_k=50)), 2)
        m.checkpoint()
        self.assertNotIn(b"secret", wal.read_bytes())
        self.assertLess(wal.stat().st_size, before / 5)
        self.assertFalse(m.forget(dead[0]))  # Gone from the running worker too
        self.assertFalse(abandoned.forget(dead_abandoned))
        self.assertEqual(abandoned.recall("secret"), [])
        after = m.remember("after")
        self.db.close()
        with self.open() as db:
            reopened = AgentMemory("assistant", "alex", db=db)
            self.assertEqual({h.memory_id for h in reopened.recall("x", top_k=50)}, {later, forever, after})

    def test_shared_database_owns_the_clock(self):
        with self.assertRaises(ValueError):
            self.memory(clock=lambda: 0.0)

    def test_dedup_expiration_and_filter_before_limit(self):
        m = self.memory()
        key = m.remember("python", ttl_seconds=2, metadata={"a": "1", "b": "2"})
        self.assertEqual(key, m.remember(" python ", metadata={"b": "2", "a": "1"}))
        other = m.remember("python", metadata={"a": "2"})
        self.assertNotEqual(key, other)
        m.remember("fallback", metadata={"a": "1"})
        self.now += 2
        hits = m.recall("python", filters={"a": "1"}, top_k=1)
        self.assertEqual([h.text for h in hits], ["fallback"])
        self.assertEqual(m.recall("python", filters={"a": "1", "b": "2"}), [])
        self.assertNotEqual(key, m.remember("python", metadata={"a": "1", "b": "2"}))

    def test_custom_embeddings_and_model_isolation(self):
        vectors = {"bicycle": [1, 0], "bike": [1, 0], "laptop": [0, 1]}
        m = self.memory(embed=vectors.__getitem__, model_id="demo-v1")
        m.remember("laptop")
        m.remember("bicycle")
        self.assertEqual(m.recall("bike", top_k=1)[0].text, "bicycle")
        self.assertEqual(self.memory(embed=vectors.__getitem__, model_id="demo-v2").recall("bike"), [])
        wrong = self.memory(embed=lambda _: [1], model_id="demo-v1")
        with self.assertRaisesRegex(BloodVectorError, "DimensionMismatch"):
            wrong.remember("wrong")
        with self.assertRaisesRegex(BloodVectorError, "DimensionMismatch"):
            wrong.recall("bike")

    def test_importance_and_recency(self):
        m = self.memory(embed=lambda _: [1], model_id="constant")
        m.remember("older")
        self.now += 604800
        m.remember("newer")
        m.remember("critical", importance=1)
        hits = m.recall("anything")
        self.assertEqual([h.text for h in hits], ["critical", "newer", "older"])
        self.assertGreater(hits[1].score, hits[2].score)
        self.assertEqual(m.recall("q", top_k=0), [])

    def test_invalid_input(self):
        m = self.memory()
        for args in ({"ttl_seconds": 0}, {"importance": float("nan")}, {"importance": -1}):
            with self.assertRaises(ValueError):
                m.remember("abc", **args)
        with self.assertRaises(TypeError):
            m.remember("abc", metadata={"x": 1})
        with self.assertRaises(ValueError):
            self.memory(embed=lambda _: [1])
        with self.assertRaisesRegex(BloodVectorError, "ZeroNorm"):
            self.memory(embed=lambda _: [0], model_id="zero").remember("bad")
        self.assertEqual(m.recall("abc"), [])

    def test_worker_crash_and_owned_client(self):
        key = self.memory().remember("survives")
        self.db._process.kill()
        self.db._process.wait()
        with AgentMemory("assistant", "alex", path=self.path) as reopened:
            self.assertEqual(reopened.recall("survives")[0].memory_id, key)
            self.assertTrue(reopened.forget(key))
        with AgentMemory("assistant", "alex", path=self.path) as reopened:
            self.assertEqual(reopened.recall("survives"), [])

    def test_bounded_ranking_matches_full_filtered_sort(self):
        memory = self.memory(embed=lambda _: [1], model_id="ties")
        expected = []
        for i in range(73):
            priority = (i * 3 % 7) / 7
            group = str(i % 2)
            key = memory.remember(f"entry {i}", metadata={"group": group}, importance=priority)
            if group == "1":
                expected.append((-priority, key))
        expected.sort()
        for k in [1, 3, 8, 35, 100]:
            hits = memory.recall("q", top_k=k, filters={"group": "1"})
            self.assertEqual([h.memory_id for h in hits], [key for _, key in expected[:k]])
