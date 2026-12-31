import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sdk/python/src"))

from bloodvector import SearchHit


class ContractTest(unittest.TestCase):
    def test_reference_distances(self):
        fixture = json.loads((HERE / "fixtures/cosine.json").read_text())
        q = fixture["query"]
        hits = []
        for key, vector in fixture["records"].items():
            dot = sum(a * b for a, b in zip(q, vector, strict=True))
            distance = 1 - dot / (math.hypot(*q) * math.hypot(*vector))
            hits.append(SearchHit(key, distance, 1))
        hits.sort(key=lambda hit: (hit.distance, hit.record_id))
        self.assertEqual([[hit.record_id, hit.distance] for hit in hits], fixture["expected"])

    def test_hit_preserves_version(self):
        self.assertEqual(SearchHit("a", 0.5, 3).version, 3)
