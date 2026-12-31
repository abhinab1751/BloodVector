# BloodVector

A local vector database project for AI agents, with a Blood engine and a Python SDK.

**Status** — The Blood engine supports named in-memory collections, vector insertion, retrieval, updates, deletion, [exact top-K cosine search](engine/README.md#exact-search) and [optional HNSW indexing](engine/README.md#hnsw-search). Use [DiskStore](engine/README.md#disk-storage) for experimental local persistence and Store for temporary data. The Python transport is still planned.

## Run the starter checks

From the repository root with Python 3.10 or newer, run

```sh
python3 -m unittest discover -s tests -v
python3 examples/inspect_fixture.py
```

With the [Blood compiler](https://github.com/anomalyco/blood) installed, check the engine package separately.

```sh
cd engine
blood test
```

## Repository guide

| Directory | Purpose |
| --- | --- |
| [engine](engine) | Blood package, collection rules and engine tests |
| [sdk/python](sdk/python) | Python client package and public types |
| [tests](tests) | Cross-language fixtures and Python tests |
| [examples](examples) | Offline examples with synthetic vectors |
| [benchmarks](benchmarks) | Performance and correctness experiments |
| [docs](docs/architecture.md) | System design and scaling decisions |

Run checks before submitting changes. Keep generated databases under `data/` and use synthetic records in examples.
