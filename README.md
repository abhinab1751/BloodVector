# BloodVector

A local vector database project for AI agents, with a Blood engine and a Python SDK.

**Status** — The Blood engine supports named in-memory collections, vector insertion, retrieval, updates, deletion, [exact top-K cosine search](engine/README.md#exact-search) and [optional HNSW indexing](engine/README.md#hnsw-search). Use [DiskStore](engine/README.md#disk-storage) for experimental local persistence and Store for temporary data. The [Python SDK](sdk/python/README.md) starts a local Blood worker over private pipes.

## Agent memory

[AgentMemory](docs/agent-memory.md) stores text, vectors and metadata in the Blood journal. Recall is scoped by agent, user and model. Try the offline demo, install the [ready-made local model](docs/agent-memory.md#ready-made-local-model) for recall by meaning, or supply your own embedding function. Rebuild the worker when upgrading to the BV03 protocol.

## Install a prebuilt package

Each successful [Wheels run](https://github.com/abhinab1751/BloodVector/actions/workflows/wheels.yml) has a package for Apple silicon Macs and one each for x86-64 and arm64 Linux. Sign in to GitHub, open a run, download the one for your computer and unzip it. The worker is inside, so you need Python 3.10+ and no Blood compiler.

```sh
python3 -m pip install ./bloodvector-*.whl
```

BloodVector is not on PyPI yet. [Releasing](docs/releasing.md) describes how to publish it. See the [supported systems](sdk/python/README.md).

## Build from source

From the repository root, use Python 3.10+, a virtual environment and Blood 0.0.28 with a native toolchain. Rebuild the worker after pulling engine changes.

```sh
python3 scripts/build_worker.py
python3 -m pip install -e ./sdk/python
python3 examples/python_sdk.py
python3 examples/agent_memory.py
python3 -m unittest discover -s tests -v
python3 examples/inspect_fixture.py
```

With the [Blood compiler](https://github.com/anomalyco/blood) installed, check the engine package separately.

```sh
cd engine
blood test
```

## Measure search performance

See the [scalability suite](benchmarks/README.md) and [Linux measurements](benchmarks/baseline/README.md) for exact search, HNSW, concurrent SDK calls and local comparison libraries. The results depend on the vector distribution and hardware.

## Repository guide

| Directory | Purpose |
| --- | --- |
| [engine](engine) | Blood package, collection rules and engine tests |
| [sdk/python](sdk/python) | Python client package and public types |
| [tests](tests) | Cross-language fixtures and Python tests |
| [examples](examples) | Offline examples with synthetic vectors |
| [benchmarks](benchmarks) | Performance and correctness experiments |
| [docs](docs/architecture.md) | System design and scaling decisions |

Run checks before submitting changes. GitHub Actions runs the [same checks](.github/workflows/tests.yml) on every pull request and every push to main. Keep generated databases under `data/` and use synthetic records in examples.

## Licence

BloodVector is available under the [MIT License](LICENSE).
