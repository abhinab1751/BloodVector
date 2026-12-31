"""Check read visibility while appending vectors and reconstructing a store."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter as clock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sdk/python/src"))

from bloodvector import BloodVector


def main():
    with TemporaryDirectory() as path:
        with BloodVector(path) as db:
            db.create_collection("mixed", 128)
            for i in range(1000):
                db.insert("mixed", str(i), [1.0] + [float(i % 17)] * 127)
            db.build_hnsw("mixed")

            def write_and_read(i):
                row = [0.0] * 128
                row[i + 1] = 1.0
                key = f"new-{i}"
                db.insert("mixed", key, row)
                hit = db.search("mixed", row, top_k=1, ef_search=48)[0]
                if hit.record_id != key or hit.distance != 0:
                    raise AssertionError(f"missing committed record {key}")

            start = clock()
            with ThreadPoolExecutor(4) as pool:
                list(pool.map(write_and_read, range(100)))
            duration = clock() - start
            if not db.has_hnsw("mixed"):
                raise AssertionError("unexpected invalidation")
            db.insert("mixed", "overflow", [-1.0] * 128)
            if db.has_hnsw("mixed"):
                raise AssertionError("expected exact fallback after overflow")
            db.checkpoint()
        start = clock()
        with BloodVector(path) as reopened:
            if reopened.count("mixed") != 1101 or reopened.has_hnsw("mixed"):
                raise AssertionError("incorrect recovery")
            print(f"100 verified insert/search pairs in {duration:.3f}s, "
                  f"1101 records reopened in {clock() - start:.3f}s")


if __name__ == "__main__":
    main()
