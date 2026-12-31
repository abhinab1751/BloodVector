# Benchmark plan

Validate rankings against exact search before timing. Start at 10,000 vectors, then 100,000 and 1 million. Use 768 float32 dimensions and k = 10. Record the dataset seed, compiler, hardware, filter selectivity and client count.

Report p50, p95 and p99 latency, throughput, peak memory and recall@10. Separate embedding time from search. Keep raw output in `benchmarks/results/`.

## Small HNSW comparison

Run `python3 benchmarks/run_hnsw.py` from the repository root with Blood 0.0.28 and a native compiler installed. The launcher builds a temporary release executable. It generates 2,000 synthetic 32-dimensional vectors and 100 held-out queries from a fixed seed. Each breadth uses identical queries, with exact cosine search immediately before graph search. Recall@10 is the fraction of 1,000 exact neighbor IDs retrieved across all queries.

One Linux x86-64 run with M = 12 and ef_construction = 80 took 247 ms to build. Mean times below exclude graph construction.

| ef_search | Recall@10 | Exact mean (µs) | HNSW mean (µs) |
| ---: | ---: | ---: | ---: |
| 16 | 82.1% | 138.3 | 41.4 |
| 48 | 97.3% | 147.7 | 94.1 |
| 96 | 99.9% | 136.8 | 144.7 |

This is a smoke benchmark with no warmup or latency percentiles. Repeat on representative embeddings and hardware before estimating capacity. Larger search breadth can cost more than a full scan.
