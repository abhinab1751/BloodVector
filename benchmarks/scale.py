"""Reproducible end-to-end cosine search benchmark. Run one backend per process."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import threading
from time import perf_counter as clock

for env in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "RAYON_NUM_THREADS"):
    os.environ[env] = "1"
os.environ["ANONYMIZED_TELEMETRY"] = "False"

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sdk/python/src"))
K = 10


def normalize(x):
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def dataset(n, d, count, seed, mode):
    """Fixed-size blocks keep generation and ground truth independent of corpus size."""
    rng = np.random.default_rng(seed)
    centers = normalize(rng.standard_normal((64, d), dtype=np.float32))

    def sample(size):
        noise = normalize(rng.standard_normal((size, d), dtype=np.float32))
        if mode == "uniform":
            return noise
        return normalize(noise + centers[rng.integers(64, size=size)])

    queries = sample(count)
    def blocks():
        for start in range(0, n, 2048):
            yield start, sample(min(n - start, 2048))
    return queries, blocks()


def local_data(corpus, queries):
    """Read real embedding matrices without copying the complete corpus."""
    def unit_rows(rows):
        if rows.dtype.kind != "f":
            raise ValueError("expected floating point .npy arrays")
        x = np.asarray(rows, dtype=np.float64)
        norms = np.linalg.norm(x, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or np.any(norms == 0):
            raise ValueError("embeddings must be finite and nonzero")
        return np.ascontiguousarray(x / norms, dtype=np.float32)

    def blocks():
        for start in range(0, len(corpus), 2048):
            yield start, unit_rows(corpus[start:start + 2048])
    return unit_rows(queries), blocks()


def reference(queries, blocks):
    q = normalize(queries.astype(np.float64))
    scores = np.full((len(q), K), -np.inf)
    ids = np.full((len(q), K), -1)
    for start, block in blocks:
        sims = q @ normalize(block.astype(np.float64)).T
        merged = np.concatenate((scores, sims), axis=1)
        labels = np.broadcast_to(np.arange(start, start + len(block)), sims.shape)
        all_ids = np.concatenate((ids, labels), axis=1)
        keep = np.argpartition(merged, -K, axis=1)[:, -K:]
        scores = np.take_along_axis(merged, keep, axis=1)
        ids = np.take_along_axis(all_ids, keep, axis=1)
    return [set(map(int, row)) for row in ids]


def measure(search, queries, truth, threads):
    for q in queries[:10]:
        search(q)

    def run(i):
        begin = clock()
        hits = search(queries[i])
        return clock() - begin, hits

    with ThreadPoolExecutor(threads) as pool:
        begin = clock()
        results = list(map(run, range(len(queries)))) if threads == 1 else list(
            pool.map(run, range(len(queries))))
        elapsed = clock() - begin
    correct = 0
    for (_, hits), expected in zip(results, truth):
        if len(hits) != K or len(set(hits)) != K:
            raise ValueError("missing or duplicate search result")
        correct += len(set(hits) & expected)
    times = np.array([t for t, _ in results]) * 1000
    return dict(clients=threads, recall_at_10=correct / (K * len(truth)),
                qps=round(len(results) / elapsed, 2),
                **{f"p{p}_ms": round(float(np.percentile(times, p)), 4) for p in (50, 95, 99)},
                latency_ms=times.round(5).tolist())


class Memory:
    def __init__(self):
        self.done = threading.Event()
        self.proc = psutil.Process()
        self.peak = 0
        self.worker_peak = 0

    def sample(self):
        while not self.done.is_set():
            try:
                child = sum(p.memory_info().rss for p in self.proc.children())
                self.peak = max(self.peak, self.proc.memory_info().rss + child)
                self.worker_peak = max(self.worker_peak, child)
            except psutil.NoSuchProcess:
                pass
            self.done.wait(0.01)

    def __enter__(self):
        self.thread = threading.Thread(target=self.sample, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.done.set()
        self.thread.join()


def prepare(args, root, stack):
    d = args.dim
    if args.backend == "bloodvector":
        from bloodvector import BloodVector
        db = stack.enter_context(BloodVector(root))
        db.create_collection("bench", d)

        def add(start, block):
            rows = [(str(i), x) for i, x in enumerate(block.tolist(), start)]
            for i in range(0, len(rows), args.batch):
                db.insert_many("bench", rows[i:i + args.batch])

        def search(q, ef):
            return [int(h.record_id) for h in db.search("bench", q.tolist(), K, ef_search=ef)]

        return add, search, db

    if args.backend == "faiss":
        import faiss
        faiss.omp_set_num_threads(1)
        index = faiss.IndexFlatIP(d)
        return (lambda start, block: index.add(block),
                lambda q, ef: index.search(q[None, :], K)[1][0].tolist(), index)

    if args.backend == "qdrant":
        from qdrant_client import QdrantClient, models
        client = QdrantClient(":memory:")
        stack.callback(client.close)
        client.create_collection("bench", vectors_config=models.VectorParams(
            size=d, distance=models.Distance.COSINE))

        def add(start, block):
            client.upsert("bench", models.Batch(ids=list(range(start, start + len(block))),
                                                vectors=block.tolist()))

        def search(q, ef):
            points = client.query_points("bench", query=q.tolist(), limit=K, with_payload=False)
            return [int(p.id) for p in points.points]
        return add, search, client

    import chromadb
    client = chromadb.EphemeralClient()
    collection = client.create_collection("bench", embedding_function=None,
                                          configuration={"hnsw": {"space": "cosine", "num_threads": 1}})

    def add(start, block):
        collection.add(ids=[str(i) for i in range(start, start + len(block))], embeddings=block)

    def search(q, ef):
        return list(map(int, collection.query(query_embeddings=q[None, :],
                                               n_results=K, include=[])["ids"][0]))
    return add, search, collection


def benchmark(a, root):
    def data():
        if a.mode == "local":
            return local_data(a.corpus, a.held_out)
        return dataset(a.rows, a.dim, a.queries, a.seed, a.mode)
    queries, blocks = data()
    truth = reference(queries, blocks)
    output = dict(rows=a.rows, dim=a.dim, queries=a.queries, seed=a.seed, mode=a.mode,
                  backend=a.backend, platform=platform.platform(), python=platform.python_version(),
                  numpy=np.__version__, k=K, warmup=min(10, a.queries), results={})
    if a.backend != "bloodvector":
        package = {"faiss": "faiss-cpu", "chroma": "chromadb", "qdrant": "qdrant-client"}
        output["package_version"] = importlib.metadata.version(package[a.backend])
    with ExitStack() as stack, Memory() as memory:
        add, search, db = prepare(a, root, stack)
        elapsed = 0.0
        for start, block in data()[1]:
            t = clock()
            add(start, block)
            elapsed += clock() - t
        output.update(ingest_s=round(elapsed, 4), rows_per_s=round(a.rows / elapsed, 1))

        def record(name, fn):
            for threads in a.clients:
                stats = measure(fn, queries, truth, threads)
                output["results"][f"{name}_c{threads}"] = stats
                print(name, {k: v for k, v in stats.items() if k != "latency_ms"}, flush=True)

        if a.backend == "bloodvector":
            if db.count("bench") != a.rows:
                raise ValueError("incomplete ingestion")
            output["batch"] = a.batch
            output["wal_bytes"] = (root / "vectors.wal").stat().st_size
            record("exact", lambda q: search(q, None))
            if not a.exact_only:
                t = clock()
                db.build_hnsw("bench", m=12, ef_construction=200, seed=42)
                output.update(build_s=round(clock() - t, 4), m=12, ef_construction=200, graph_seed=42)
                if not db.has_hnsw("bench"):
                    raise ValueError("index missing")
                for ef in a.ef:
                    record(f"hnsw_{ef}", lambda q: search(q, ef))
        else:
            record(a.backend, lambda q: search(q, None))
    output.update(peak_rss_mib=round(memory.peak / 2**20, 2),
                  child_peak_mib=round(memory.worker_peak / 2**20, 2))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["bloodvector", "faiss", "chroma", "qdrant"], default="bloodvector")
    parser.add_argument("--rows", type=int, default=10000)
    parser.add_argument("--dim", type=int, default=384)
    parser.add_argument("--batch", type=int, default=1000, help="bloodvector rows per disk sync")
    parser.add_argument("--queries", type=int, default=200)
    parser.add_argument("--clients", type=int, nargs="+", default=[1])
    parser.add_argument("--seed", type=int, default=7919)
    parser.add_argument("--mode", choices=["uniform", "clustered"], default="clustered")
    parser.add_argument("--ef", type=int, nargs="+", default=[16, 48, 96, 128])
    parser.add_argument("--exact-only", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--corpus", type=Path, help="local float .npy corpus")
    parser.add_argument("--held-out", type=Path, help="local float .npy queries")
    args = parser.parse_args()
    if args.corpus or args.held_out:
        if not args.corpus or not args.held_out:
            parser.error("supply both --corpus and --held-out")
        args.corpus = np.load(args.corpus, mmap_mode="r", allow_pickle=False)
        args.held_out = np.load(args.held_out, mmap_mode="r", allow_pickle=False)
        if (args.corpus.ndim != 2 or args.held_out.ndim != 2
                or args.corpus.shape[1] != args.held_out.shape[1]):
            parser.error("expected two matrices with the same column count")
        args.rows, args.dim = args.corpus.shape
        args.queries = len(args.held_out)
        args.mode, args.seed = "local", None
    if args.rows < K or min(args.dim, args.queries, args.batch, *args.clients, *args.ef) <= 0:
        parser.error("need at least 10 rows and positive parameters")
    if args.backend == "bloodvector" and not args.exact_only and max(K, *args.ef) >= args.rows:
        parser.error("ef must be below row count to exercise graph search")
    with tempfile.TemporaryDirectory() as tmp:
        result = benchmark(args, Path(tmp))
    target = args.output or ROOT / "benchmarks/results" / (
        f"{args.backend}-{args.mode}-{args.rows}x{args.dim}-{args.seed}.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2) + "\n")
    print({k: v for k, v in result.items() if k != "results"})
    print(target)


if __name__ == "__main__":
    main()
