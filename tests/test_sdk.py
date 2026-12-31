"""Integration tests against a compiled worker. Build with scripts/build_worker.py."""
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sdk/python/src"))

from bloodvector import BloodVector, BloodVectorError, WorkerError, client


class SDKTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="vector test ")
        self.addCleanup(tmp.cleanup)
        self.path = tmp.name
        self.db = BloodVector(self.path)
        self.addCleanup(self.db.close)
        self.db.create_collection("docs", dimension=2)

    def test_persistent_crud(self):
        db = self.db
        db.insert("docs", "猫\n☕", [1, 2])
        db.insert("docs", "remove", [0, 2])
        db.checkpoint()
        db.update("docs", "猫\n☕", [3, 4])
        db.delete("docs", "remove")
        db.close()
        with BloodVector(self.path) as reopened:
            self.assertEqual(reopened.count("docs"), 1)
            self.assertEqual(reopened.get("docs", "猫\n☕"), [3, 4])
            reopened.drop_collection("docs")
            with self.assertRaisesRegex(BloodVectorError, "MissingCollection"):
                reopened.count("docs")

    def test_search(self):
        db = self.db
        for key, vector in [("z", [2, 0]), ("a", [1, 0]), ("x", [0, 1]), ("b", [-1, 0])]:
            db.insert("docs", key, vector)
        hits = db.search("docs", [1, 0], top_k=5)
        self.assertEqual([(h.record_id, h.distance) for h in hits],
                         [("a", 0), ("z", 0), ("x", 1), ("b", 2)])
        self.assertEqual(db.search("docs", [1, 0], top_k=0), [])
        db.build_hnsw("docs", m=4, ef_construction=16)
        self.assertTrue(db.has_hnsw("docs"))
        self.assertEqual(db.search("docs", [1, 0], top_k=2, ef_search=3), hits[:2])
        db.delete("docs", "a")
        self.assertFalse(db.has_hnsw("docs"))
        self.assertEqual(db.search("docs", [1, 0], ef_search=2), hits[1:])

    def test_errors_are_recoverable(self):
        db = self.db
        db.insert("docs", "x", [1, 0])
        with self.assertRaisesRegex(BloodVectorError, "RecordExists"):
            db.insert("docs", "x", [2, 3])
        for vector, code in [([1], "DimensionMismatch"), ([0, 0], "ZeroNorm"),
                             ([1, float("nan")], "NonFinite")]:
            with self.assertRaisesRegex(BloodVectorError, code):
                db.update("docs", "x", vector)
        with self.assertRaisesRegex(BloodVectorError, "InvalidConfig"):
            db.build_hnsw("docs", m=1)
        with self.assertRaises(ValueError):
            db.search("docs", [1, 2], top_k=-1)
        self.assertEqual(db.get("docs", "x"), [1, 0])

    def test_lock_and_close(self):
        with self.assertRaisesRegex(BloodVectorError, "Locked"):
            BloodVector(self.path)
        self.db.close()
        self.db.close()
        with self.assertRaises(WorkerError):
            self.db.count("docs")
        with BloodVector(self.path) as db:
            self.assertEqual(db.count("docs"), 0)

    def test_large_roundtrip(self):
        row = [1.25, -2.5] * 32768
        self.db.create_collection("large", len(row))
        self.db.insert("large", "big", row)
        self.assertEqual(self.db.get("large", "big"), row)

    def test_concurrent_callers(self):
        db = self.db
        def roundtrip(i):
            db.insert("docs", str(i), [i, 1])
            return db.get("docs", str(i))[0]
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(roundtrip, range(16))), list(range(16)))

    def test_insert_many(self):
        db = self.db
        db.insert_many("docs", ((f"id-{i}", [i, 1]) for i in range(1000)))
        db.insert_many("docs", [])
        with self.assertRaisesRegex(BloodVectorError, "RecordExists"):
            db.insert_many("docs", [("new", [1, 2]), ("id-7", [1, 2])])
        with self.assertRaisesRegex(BloodVectorError, "DimensionMismatch"):
            db.insert_many("docs", [("new", [1, 2]), ("short", [1])])
        with self.assertRaisesRegex(BloodVectorError, "MissingCollection"):
            db.insert_many("missing", [("new", [1, 2])])
        with patch.object(client, "_MAX_FRAME", 100), self.assertRaisesRegex(ValueError, "smaller batches"):
            db.insert_many("docs", ((f"new-{i}", [1, 2]) for i in range(10)))
        db.close()
        with BloodVector(self.path) as reopened:
            self.assertEqual(reopened.count("docs"), 1000)
            self.assertEqual(reopened.get("docs", "id-999"), [999, 1])

    def test_kill_during_batches_keeps_whole_batches(self):
        """Every acknowledged batch survives, and no batch is ever half saved."""
        self.db.create_collection("wide", 384)
        self.db.checkpoint()
        self.db.close()
        size = 500
        for attempt in range(8):
            with BloodVector(self.path) as db:
                start = db.count("wide")
                threading.Timer(0.05 + attempt * 0.013, db._process.kill).start()
                saved = 0
                try:
                    while True:
                        first = start + saved * size
                        db.insert_many("wide", [(str(first + i), [1.0 + i] * 384) for i in range(size)])
                        saved += 1
                except WorkerError:
                    pass
            with BloodVector(self.path) as db:
                count = db.count("wide")
                self.assertIn(count - start, (saved * size, (saved + 1) * size))
                if count:
                    self.assertEqual(db.get("wide", str(count - 1)), [500.0] * 384)

    def test_worker_exit(self):
        self.db.insert("docs", "saved", [1, 2])
        self.db._process.kill()
        self.db._process.wait()
        with self.assertRaises(WorkerError):
            self.db.count("docs")
        with BloodVector(self.path) as db:
            self.assertEqual(db.get("docs", "saved"), [1, 2])

    def test_corrupt_journal(self):
        self.db.close()
        (Path(self.path) / "vectors.wal").write_bytes(b"bad")
        with self.assertRaisesRegex(BloodVectorError, "CorruptJournal"):
            BloodVector(self.path)

    def test_metrics_and_collection_count(self):
        self.assertEqual(self.db.collection_count(), 1)
        self.assertEqual(self.db.dot_product([1, -2], [3, 4]), -5)
        self.assertEqual(self.db.euclidean_distance([0, 0], [3, 4]), 5)
        with self.assertRaisesRegex(BloodVectorError, "DimensionMismatch"):
            self.db.dot_product([1], [1, 2])
