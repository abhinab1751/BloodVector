# BloodVector

[![Tests](https://github.com/abhinab1751/BloodVector/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/abhinab1751/BloodVector/actions/workflows/tests.yml?query=branch%3Amain)
[![Wheels](https://github.com/abhinab1751/BloodVector/actions/workflows/wheels.yml/badge.svg?branch=main)](https://github.com/abhinab1751/BloodVector/actions/workflows/wheels.yml?query=branch%3Amain)
[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Local memory for AI agents, on a vector database written from scratch.** The storage engine and search index are written in [Blood](https://github.com/anomalyco/blood), a compiled language. You use them from Python, with no server to run and no API key.

```python
from bloodvector import AgentMemory

with AgentMemory("assistant", "sam", path="./data") as memory:
    memory.remember("I prefer Python for development.", metadata={"topic": "coding"})
    memory.remember("I play football on weekends.", metadata={"topic": "hobbies"})

# Open it again, as your agent would after a restart.
with AgentMemory("assistant", "sam", path="./data") as memory:
    print(memory.recall("Which language do I prefer?", top_k=1)[0].text)
```

```text
I prefer Python for development.
```

- **Agent memory.** Store text with metadata, importance and an expiry time. Each agent and user pair has its own memories.
- **Works with AI apps.** A [local MCP server](docs/mcp.md) lets apps such as Claude and Cursor share one memory, with no code.
- **Durable writes.** Every write is checksummed and synced to a journal before it is acknowledged. A [crash test](tests/crash_recovery.py) kills the process after acknowledged writes and checks that they are still there.
- **Exact and approximate search.** Exact cosine search is the default. An HNSW graph index, also written from scratch, is there for larger collections.
- **Your choice of embeddings.** Start with built-in word matching, add a [small local model](docs/agent-memory.md#ready-made-local-model) to recall by meaning, or pass your own function.

> [!NOTE]
> BloodVector is an early, experimental release. Keep backups of important data. It is not on PyPI yet.

## Quick start

You need Python 3.10+ on an Apple silicon Mac (macOS 15 or later) or 64-bit Linux ([supported systems](sdk/python/README.md)).

1. Sign in to GitHub and open the latest [successful Wheels run](https://github.com/abhinab1751/BloodVector/actions/workflows/wheels.yml?query=branch%3Amain+is%3Asuccess). Under **Artifacts**, download `wheel-macos-arm64`, `wheel-linux-x86_64` or `wheel-linux-arm64`, and unzip it.
2. In the folder with the `.whl` file, install it in a virtual environment. The compiled engine is inside, so you don't need the Blood compiler.

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   python3 -m pip install ./bloodvector-*.whl
   ```

3. Save the example above as `quickstart.py` and run `python3 quickstart.py`. It creates a `data` folder that holds the memories.

You can also [build from source](#build-from-source).

## Connect it to AI apps

Claude, Cursor and other apps that support MCP can use BloodVector as their long-term memory. Follow the [setup guide](docs/mcp.md), then tell one app "Remember that I cycle to work every day" and ask another how you commute.

## Use it as a vector database

If you already have vectors, use the database directly.

```python
from bloodvector import BloodVector

with BloodVector("./vectors") as db:
    db.create_collection("documents", dimension=3)
    db.insert("documents", "doc1", [0.1, 0.5, 0.9])
    db.insert("documents", "doc2", [0.9, 0.1, 0.0])
    for hit in db.search("documents", [0.2, 0.4, 0.8], top_k=5):
        print(hit.record_id, round(hit.distance, 3))
```

```text
doc1 0.008
doc2 0.735
```

To load many vectors, pass them to `insert_many` in batches. Each batch is synced to disk once, and is saved completely or not at all.

```python
rows = [(f"doc{i}", [1.0, i, 0.5]) for i in range(5000)]
with BloodVector("./many") as db:
    db.create_collection("documents", dimension=3)
    for i in range(0, len(rows), 1000):
        db.insert_many("documents", rows[i:i + 1000])
    print(db.count("documents"))
```

```text
5000
```

See the [Python SDK](sdk/python/README.md) for every call and the [agent memory guide](docs/agent-memory.md) for filters, expiry, ranking and embeddings.

## How it works

```mermaid
flowchart TD
    subgraph python["Your Python process"]
        app["Your agent or app"] --> memory["AgentMemory<br/>embeds text"]
        app --> client["BloodVector client"]
        memory --> client
    end
    subgraph worker["Blood worker process"]
        dispatch["Request handler"] -->|"write"| journal["Journal writer"]
        dispatch -->|"search"| search["Exact scan or HNSW graph"]
        dispatch -->|"recall"| recall["Filter and rank memories"]
        search --> ram["Vectors and memories in RAM"]
        recall --> ram
    end
    client <-->|"private pipes"| dispatch
    journal -->|"1. sync"| disk[("vectors.wal on disk")]
    journal -->|"2. apply"| ram
    disk -.->|"replay on open"| ram
```

- **One worker per database.** The Python client starts the worker and talks to it over private pipes, so no network port is open. A lock file stops a second process from opening the same database.
- **Journal first.** A write reaches disk before it changes memory. On open, the worker replays the journal, checks every checksum and drops a half-written final record.
- **Search.** Exact search scans every vector and keeps the best matches in a bounded heap. The HNSW index lives in RAM, so rebuild it after reopening a database.
- **Recall.** Memories are filtered by scope, metadata and expiry, then ranked by similarity, importance and age. Recall always scans its scope exactly and doesn't use HNSW.

Read more about the [engine and file format](engine/README.md) and the [design and planned work](docs/architecture.md).

## Benchmarks

On an Apple silicon MacBook Air with 100,000 vectors, HNSW answered **about 40 times as many queries per second** as exact search while finding **94.7%** of the true top 10.

| Search | Recall@10 | Queries per second | Median latency | p95 latency |
| --- | ---: | ---: | ---: | ---: |
| Exact | 100% | 23 | 42.03 ms | 45.97 ms |
| HNSW, `ef_search=16` | 52.4% | 2,241 | 0.26 ms | 0.34 ms |
| HNSW, `ef_search=48` | 84.2% | 1,250 | 0.51 ms | 1.00 ms |
| HNSW, `ef_search=96` | 94.7% | 925 | 0.70 ms | 6.10 ms |
| HNSW, `ef_search=128` | 96.9% | 810 | 0.79 ms | 6.61 ms |

This is a single run with 384-dimensional synthetic clustered vectors, 100 queries and one client, timed from Python. `ef_search` sets how much of the graph a query explores.

Know these costs before you rely on it:

- **Load in batches.** `insert` syncs every vector to disk on its own. On the same Mac, loading the 100,000 vectors that way took 8.5 minutes (195 per second). With `insert_many` and 1,000 vectors per batch, it took 2.0 seconds (48,987 per second).
- **Building the index takes time.** It took 2.3 minutes for the 100,000 vectors.
- **Recall depends on your data.** On uniformly random vectors, which have no clusters to follow, HNSW with `ef_search=96` found only 49.1% of the true top 10 at 10,000 rows on [Linux](benchmarks/baseline/diverse-links/README.md). Test with your own embeddings, or use exact search.

To run the same test, [build from source](#build-from-source) and then:

```sh
python3 -m pip install -r benchmarks/requirements.txt
python3 benchmarks/scale.py --rows 100000 --queries 100
```

The [benchmark guide](benchmarks/README.md) explains the method and how to use your own embeddings. The [Linux baseline](benchmarks/baseline/README.md) includes 1 million vectors and comparisons with FAISS, Chroma and Qdrant's local mode.

## Build from source

You need Python 3.10+, a C toolchain and the [Blood compiler](https://github.com/anomalyco/blood) 0.0.28. In a virtual environment, from the repository root:

```sh
python3 scripts/build_worker.py
python3 -m pip install -e ./sdk/python
python3 examples/agent_memory.py
```

Rebuild the worker after pulling engine changes.

## Contributing

Run the checks before you open a pull request. GitHub Actions runs [these and a few more](.github/workflows/tests.yml) on every pull request.

```sh
python3 -m unittest discover -s tests -v
python3 tests/crash_recovery.py
cd engine && blood check && blood lint && blood test
```

| Directory | What's inside |
| --- | --- |
| [engine](engine) | Storage, search, HNSW and memory, written in Blood |
| [sdk/python](sdk/python) | The Python package |
| [tests](tests) | Python, contract and crash recovery tests |
| [examples](examples) | Small scripts that run offline, plus one that downloads the local model |
| [benchmarks](benchmarks) | Benchmark scripts and saved results |
| [docs](docs) | Agent memory, [AI app setup](docs/mcp.md), architecture and [releasing](docs/releasing.md) |

Keep generated databases under `data/` and use synthetic records in examples.

## License

[MIT](LICENSE)
