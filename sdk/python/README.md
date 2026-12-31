# BloodVector Python SDK

A local vector database and memory store for AI agents. The client starts a bundled Blood worker over private pipes. It has no Python dependencies, except for the optional [local embedding model](https://github.com/abhinab1751/BloodVector/blob/main/docs/agent-memory.md#ready-made-local-model) and [MCP server for AI apps](https://github.com/abhinab1751/BloodVector/blob/main/docs/mcp.md).

```sh
python3 -m pip install bloodvector
```

**This is an alpha release.** Expect changes between versions, and don't make it the only copy of important data.

Prebuilt wheels include the worker, so they need Python 3.10+ and no compiler. They support Apple silicon Macs on macOS 15 or later, and x86-64 or arm64 Linux with glibc 2.34 or later (Ubuntu 22.04, Debian 12, RHEL 9). Windows, Intel Macs and Alpine Linux are not supported.

## First run

Use a new directory for this example. To read existing records on subsequent runs, omit collection creation and inserts.

```python
from bloodvector import BloodVector

with BloodVector("./data") as db:
    db.create_collection("documents", dimension=3)
    db.insert("documents", "doc1", [0.1, 0.5, 0.9])
    db.insert("documents", "doc2", [0.9, 0.1, 0.0])
    for hit in db.search("documents", [0.2, 0.4, 0.8], top_k=5):
        print(hit.record_id, hit.distance)
    db.checkpoint()

with BloodVector("./data") as db:
    print(db.count("documents"))
    print(db.get("documents", "doc1"))
```

## API and behavior

- `create_collection(name, dimension)`, `collection_count()`, `count(name)` and `drop_collection(name)` manage named collections. Dropping one deletes its records.
- `insert(name, record_id, vector)` requires a new ID. `update(name, record_id, vector)`, `get(name, record_id)` and `delete(name, record_id)` require an existing ID. Use finite, nonzero vectors matching the collection dimension.
- `insert_many(name, records)` saves `(record_id, vector)` pairs with a single disk sync, which is much faster than separate inserts. Either every record is saved or none are, even if the process stops partway. All IDs must be new. One call can send up to 64 MiB, about 40,000 vectors of 384 dimensions, so split larger loads. Around 1,000 per call works well.
- `search(name, query, top_k=10)` returns exact matches ordered by increasing cosine distance, then ID. SearchHit.version is None because this engine has no record versions.
- After bulk inserts, call `build_hnsw(name, m=12, ef_construction=200, seed=42)`. Request approximate search with `search(name, query, top_k=10, ef_search=48)`. Check index presence with `has_hnsw(name)`. Small append batches are scanned alongside the graph. Updates, deletes, [suffix overflow](https://github.com/abhinab1751/BloodVector/blob/main/engine/README.md#hnsw-search) and restarts invalidate it. Searches fall back to exact when it is absent or the breadth covers all rows.
- `dot_product(a, b)` and `euclidean_distance(a, b)` score two vectors directly.
- Each write call syncs to disk once before it returns. `checkpoint()` compacts the journal and permanently removes expired agent memories. `close()` releases the worker and lock. Use a context manager. One client owns a directory at a time. Threads may share that client with serialized requests. Do not share a client across processes.
- `BloodVectorError.code` identifies engine failures such as Locked, RecordExists, MissingRecord, DimensionMismatch or ZeroNorm. Local argument checks can raise ValueError or TypeError. After WorkerError or a storage failure, reopen and verify pending writes before retrying. Calls are blocking. There is no automatic retry or network listener.

Use trusted local directories. For text, scoped recall and embedding providers, see [AgentMemory](https://github.com/abhinab1751/BloodVector/blob/main/docs/agent-memory.md). Keep backups of important data.

## Build from source

From the repository root, with Blood 0.0.28 and a native compiler:

```sh
python3 scripts/build_worker.py
python3 -m pip install -e ./sdk/python
python3 -m unittest discover -s tests -v
```

The editable installation finds `build/bloodvector-worker` automatically. Rebuild after engine changes. To use another worker built from the same revision, set `BLOODVECTOR_WORKER` to its absolute path or pass `worker=...` to BloodVector. To build a wheel with the worker inside, run `python3 -m pip install wheel` and `python3 scripts/build_wheel.py`.
