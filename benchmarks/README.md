# Scalability suite

Use the [measured baseline](baseline/README.md) and the [current HNSW measurements](baseline/diverse-links/README.md) as references. Rebuild the Blood 0.0.28 worker first. The comparison backends are optional. The standard SDK has no new runtime dependencies.

## Mac or Linux

From the repository root in a Python 3.10+ virtual environment, run

```sh
python3 scripts/build_worker.py
python3 -m pip install -r benchmarks/requirements.txt
python3 benchmarks/test_scale.py
python3 benchmarks/scale.py --clients 1 4
python3 benchmarks/scale.py --mode uniform
python3 benchmarks/report.py > benchmarks/results/README.md
python3 benchmarks/mixed.py
python3 tests/crash_recovery.py
```

Start with 10,000 rows. Temporary databases are deleted on exit. Each run saves JSON with per-query timings in `benchmarks/results/`. Pass `--output path.json` to retain repeat runs with the same dataset name. The generator and reference calculation run before backend timing begins. Allow time for durable writes and graph builds. Markedly slower ingestion is possible on devices with expensive sync operations.

## Larger runs

```sh
python3 benchmarks/scale.py --dim 768 --exact-only
python3 benchmarks/scale.py --dim 1536 --exact-only
python3 benchmarks/scale.py --rows 100000 --queries 100
python3 benchmarks/scale.py --rows 1000000 --queries 20 --exact-only
```

One million 384-dimensional float32 vectors alone require 1.536 GB plus the Blood process, index and client allocations. Vectors load through `insert_many` with 1,000 per disk sync. Change this with `--batch`; `--batch 1` syncs each vector separately, as the saved baselines did. Check available RAM and temporary storage before scaling. The million-row example measures exact scans only. Twenty samples cannot establish reliable tail latency.

## Test your own embeddings

```sh
python3 benchmarks/scale.py --corpus data/documents.npy --held-out data/queries.npy --output benchmarks/results/local.json
```

Both inputs must be two-dimensional floating point NumPy arrays with the same number of columns and finite, nonzero rows. These flags override the synthetic sizes, seed and distribution. Use representative held-out queries from the same embedding model. The harness normalizes each row, measures all queries and saves timings without vectors or input paths. For tied distances at the cutoff, the NumPy reference may select different equally valid IDs. Keep inputs outside version control.

## Optional comparisons

Use a separate Python 3.12 environment for the comparison packages. Run from the same machine with no other benchmark running.

```sh
python3 -m pip install -r benchmarks/comparisons.txt
python3 benchmarks/scale.py --backend faiss
python3 benchmarks/scale.py --backend chroma
python3 benchmarks/scale.py --backend qdrant
```

FAISS uses IndexFlatIP over unit vectors. Chroma uses an ephemeral cosine collection. Qdrant uses its in-memory Python local implementation. These runs do not measure a Qdrant server, network service or durable competitor writes. BloodVector uses its persistent worker. Ingestion rates are not comparable across durability modes or batch sizes.

## Methodology

- Default seed 7919. Generate unit float32 vectors in 2,048-row blocks. Clustered data adds normalized random noise to one of 64 unit centers and renormalizes. Uniform mode uses normalized noise alone. Queries are generated before corpus records, so keep query count, seed, NumPy version, dimension and distribution identical across engines.
- Compute independent float64 cosine ground truth in blocks and retain the best ten per query. Report mean overlap with those ten IDs. A duplicate or short response fails the run.
- Warm up on the first ten queries before measuring. Percentiles include Python API calls, serialization and lock waits inside each call. QPS uses elapsed wall time. Concurrent callers share one SDK instance and its serialized worker. Timing excludes vector generation, ground truth and recall evaluation. Common numeric library thread counts are set to one.
- Sample combined Python and direct child RSS every 10 ms from backend initialization through query execution. This may miss brief peaks and double-count shared pages. Child RSS isolates the Blood worker in these runs. WAL bytes exclude temporary checkpoint copies and the in-memory graph.
- HNSW uses M=12, construction breadth 200 and seed 42. Supply search widths with `--ef 16 48 96 128`. Reported HNSW measurements use the SDK path, including its exact fallback when too few candidates are returned. The graph is built once after loading. No deletes or updates occur in the timed query loops.
- The mixed test separately checks concurrent insert visibility, index invalidation and checkpoint recovery. It does not measure maximum sustainable arrival rate.

## Small HNSW comparison

Run `python3 benchmarks/run_hnsw.py` from the repository root with Blood 0.0.28 and a native compiler installed. The launcher builds a temporary release executable. It generates 2,000 synthetic 32-dimensional vectors and 100 held-out queries from a fixed seed. Each breadth uses identical queries, with exact cosine search immediately before graph search. Recall@10 is the fraction of 1,000 exact neighbor IDs retrieved across all queries.

One Linux x86-64 run with M = 12 and ef_construction = 200 took 738 ms to build. Mean times below exclude graph construction.

| ef_search | Recall@10 | Exact mean (µs) | HNSW mean (µs) |
| ---: | ---: | ---: | ---: |
| 16 | 85.4% | 178.4 | 56.7 |
| 48 | 99.1% | 177.1 | 136.0 |
| 96 | 100.0% | 184.5 | 227.4 |

This is a smoke benchmark with no warmup or latency percentiles. Repeat on representative embeddings and hardware before estimating capacity. Larger search breadth can cost more than a full scan.
