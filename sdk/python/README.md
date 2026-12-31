# BloodVector Python SDK

The Python client requires a local Blood executable. It uses the standard library at runtime, except for the optional [local embedding model](../../docs/agent-memory.md#ready-made-local-model). Build from the repository root with Blood 0.0.28, Python 3.10+ and a native compiler.

```sh
python3 scripts/build_worker.py
python3 -m pip install -e ./sdk/python
python3 examples/python_sdk.py
python3 -m unittest discover -s tests -v
```

The editable installation finds `build/bloodvector-worker` automatically. For a wheel installation, set `BLOODVECTOR_WORKER` to the absolute path of a trusted worker built from the same revision, or pass `worker=...` to BloodVector. The wheel does not contain a native binary. Rebuild after engine changes.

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
- `search(name, query, top_k=10)` returns exact matches ordered by increasing cosine distance, then ID. SearchHit.version is None because this engine has no record versions.
- After bulk inserts, call `build_hnsw(name, m=12, ef_construction=200, seed=42)`. Request approximate search with `search(name, query, top_k=10, ef_search=48)`. Check index presence with `has_hnsw(name)`. Small append batches are scanned alongside the graph. Updates, deletes, [suffix overflow](../../engine/README.md#hnsw-search) and restarts invalidate it. Searches fall back to exact when it is absent or the breadth covers all rows.
- `dot_product(a, b)` and `euclidean_distance(a, b)` score two vectors directly.
- Writes sync individually. `checkpoint()` compacts the journal and permanently removes expired agent memories. `close()` releases the worker and lock. Use a context manager. One client owns a directory at a time. Threads may share that client with serialized requests. Do not share a client across processes.
- `BloodVectorError.code` identifies engine failures such as Locked, RecordExists, MissingRecord, DimensionMismatch or ZeroNorm. Local argument checks can raise ValueError or TypeError. After WorkerError or a storage failure, reopen and verify pending writes before retrying. Calls are blocking. There is no automatic retry or network listener.

Use trusted local directories. For text, scoped recall and embedding providers, see [AgentMemory](../../docs/agent-memory.md). Keep backups of important data.
