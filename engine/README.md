# BloodVector engine

Run `blood check`, `blood lint` and `blood test` here with Blood 0.0.28. Use `blood test --engine vm --skip-tag disk` for pure tests. Filesystem tests require native execution.

## Pairwise metrics

Pass two nonempty, equal-length slices of finite f32 values. The engine widens components to f64 before arithmetic and returns f64 results.

| Function | Meaning | Best match |
| --- | --- | --- |
| dot_product | Sum of component products | Highest |
| euclidean_distance | Square root of summed squared differences | Lowest |
| cosine_similarity | Normalized dot product, clamped to [-1, 1] | Highest |
| cosine_distance | One minus cosine similarity | Lowest |

The functions report `VectorError` for mismatched dimensions, empty inputs or nonfinite values. Only cosine rejects zero-length magnitudes (`ZeroNorm`). An all-zero vector is valid for Euclidean distance and dot product.

The [Python fixture](../tests/fixtures/cosine.json) gives expected distances for three orientations. Blood tests mirror those cases. The [Python SDK](../sdk/python/README.md) sends vectors to the native worker for scoring and storage.

## In-memory collections

Each `Store` owns independent collections for a single trusted local caller. Each collection has a fixed positive dimension and nonempty string IDs. Stored vectors must be finite and nonzero to support cosine search. Reads return copies. All data is discarded when the store is dropped.

```blood
test "store example" {
    let db = Store.new()
    db.create_collection("docs", 2u32)?
    db.insert("docs", "a", [3.0, 4.0])?
    let original = db.get("docs", "a")?
    db.update("docs", "a", [1.0, 0.0])?
    assert original[0] == 3.0
    assert db.count("docs")? == 1
    db.delete("docs", "a")?
    db.drop_collection("docs")?
}
```

Insert rejects duplicate IDs. Update and delete require an existing ID. Validation runs before writes so failed updates preserve the old vector. Dropping a collection discards all of its records. See [store tests](src/store_tests.blood) for error handling.

## Exact search

Call `db.search(collection, query, k)?` to get an owned vector of hits ordered by ascending cosine distance, then ascending string ID. Distances range from 0 (same direction) to 2 (opposite). Results contain the record ID and distance. Use `db.get` to fetch a vector.

```blood
test "nearest document" {
    let db = Store.new()
    db.create_collection("docs", 2u32)?
    db.insert("docs", "north", [0.0, 1.0])?
    db.insert("docs", "east", [1.0, 0.0])?
    let hits = db.search("docs", [2.0, 0.0], 1)?
    assert hits[0].record_id == "east"
    assert hits[0].distance == 0.0
}
```

Search checks the collection and query even for zero K. Queries follow the same dimension, finite-value and nonzero rules as inserted vectors. A valid query returns exactly min(K, collection size) results.

For positive K, the engine scans every vector. A bounded max-heap keeps the best candidates and copies only the winning IDs. For N records, D dimensions and L = min(K, N), worst-case time is O(ND + N log(L + 1)) assuming fixed-size IDs. Candidate storage is O(L). See [ranking and full-sort tests](src/search_tests.blood).

## Disk storage

Use a private, existing local directory for each database. The first open creates a journal if none exists. Never remove or rename the journal or lock file while the store is open. Use trusted local files only. Run this example once against a fresh directory, then reopen it with the same path to query persisted records.

```blood
test "save a vector" {
    provide { std.sys.SystemFs } {
        let db = DiskStore.open("data")?
        defer DiskStore.close(move db)
        db.create_collection("docs", 2u32)?
        db.insert("docs", "east", [1.0, 0.0])?
        db.checkpoint(0)?
    }
}
```

- **Ownership** — The caller needs the Fs capability. A nonblocking exclusive lock on `bloodvector.lock` protects cooperating writers. The linear handle must be closed. Read methods include get, count and search.
- **Commit** — Each successful mutation validates inputs, writes a frame to `vectors.wal`, requests a stable sync, then updates memory. After an I/O error, close and reopen before retrying. A write that returned an error may already be present.
- **Batches** — `insert_many(name, records)` validates every record, then commits them all in one frame with one sync. One checksum covers the batch, so recovery restores all of it or, if the frame is incomplete, none of it.
- **Format** — The file starts with ASCII BVW1. Each frame contains a u64 sequence starting at zero, u64 payload length, CRC32 of those fields, payload and CRC32 of payload. Integers and f32 bits use little-endian order. Payloads contain a one-byte operation and u64-length-prefixed UTF-8 collection name, then a u32 dimension for create or length-prefixed ID for row operations. Inserts and updates end with raw f32 components. Memory operations use a scope string in place of a collection name. Opcode 16 stores an ID, text, creation and expiry timestamps in milliseconds, importance, string metadata and f32 components. Opcode 18 deletes by scoped ID. Opcode 19 inserts a batch: a u64 record count, then a length-prefixed ID, u64 component count and f32 components for each record. Older readers cannot replay opcodes 16, 18 and 19. A checkpoint rewrites batches as single inserts.
- **Recovery** — Replay checks sequence, checksums, record structure and collection rules. An incomplete final frame is truncated. Complete checksum failures stop open. Missing files and loss of whole trailing frames cannot be detected from the journal alone. Keep independent backups.
- **Checkpoint** — Call `checkpoint(now)` explicitly to rewrite only live data and restart numbering. Memories that expired at or before `now`, in Unix milliseconds, are removed from RAM and the journal. Pass zero to keep them. The default filesystem layer writes a sibling file and atomically replaces the journal. Recovery reads the entire journal into memory. Checkpointing also builds a complete buffer and needs spare disk space. No automated compaction, transactions across several calls or encryption.

From the repository root run `python3 tests/crash_recovery.py` on Linux or macOS. It builds a temporary Blood program, kills the writer after acknowledged writes, then checks recovery in a new process. This tests process failure, not physical power loss.

## HNSW search

Build an index after loading a collection. Both Store and DiskStore expose the same build and search calls. Inside a Blood test with a populated `docs` collection of three-dimensional vectors, use

```blood
db.build_hnsw("docs", HnswConfig { m: 12, ef_construction: 200, seed: 42 })?
let hits = db.search_hnsw("docs", [1.0, 0.0, 0.0], 10, 48)?
```

- **Construction** runs synchronously. Seeded levels, greedy descent, best-first layer search and neighbor selection build a graph over existing row positions. Each upper layer has at most M outgoing links per node and the base has at most 2M. M ranges from 2 to 128 and ef_construction from M to 4096. When a list is full, links that duplicate the direction of a closer neighbor are dropped first, which keeps dense regions connected. Larger settings generally cost more build time and memory.
- **Search** ranks visited candidates using their original cosine distances, breaking ties by ID. The last argument, ef_search, must be positive and is raised to at least K. Increase it to explore more candidates. Approximation can miss true neighbors. Use `search` for guaranteed exact ranking.
- **Fallback** uses exact search if there is no index, breadth reaches collection size or traversal finds fewer than K candidates. Check `db.has_hnsw("docs")` (add `?` for DiskStore) to inspect index presence.
- **Lifetime** — For a nonempty indexed collection, inserts preserve existing graph positions. Search also scans the appended rows exactly and merges them into the candidate heap. This suffix can grow to max(1, min(1024, floor(indexed rows / 10))) records. The next insert drops the graph and triggers exact fallback. Updates and deletes invalidate it immediately. Failed validation leaves it intact. Checkpoints retain the in-memory graph. Rebuild after reopening.

Run the [comparison benchmark](../benchmarks/README.md) before selecting a breadth for your data.
