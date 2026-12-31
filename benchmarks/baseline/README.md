# BloodVector performance baseline

31 December 2026 · Linux x86-64 virtual machine · Intel Xeon Platinum 8573C reported by guest · Blood 0.0.28 release worker · Python 3.12.16 · NumPy 2.3.5 · psutil 7.2.2

**Update:** the HNSW rows below predate a change to link selection. See the [current HNSW measurements](diverse-links/README.md), which reach 96.9% recall at 100K rows. Exact search and the comparison libraries are unaffected.

**At 100K rows the best measured graph recall was 78.9%**, below the 95% target. Building the graph took 144.67 seconds. At ef_search 96 it delivered 3.91 ms p95 while the exact path delivered 121.68 ms p95 with full recall. Investigate graph connectivity and tune construction before depending on approximate retrieval for high-recall workloads.

## What to choose

- **Keep exact search for unknown workloads.** At 10,000 × 384, HNSW with ef_search 48 returned all 2,000 reference IDs for clustered queries, but only 537 of 2,000 on uniform data. Even breadth 96 reached only 41.2% on the latter. Validate on your own embeddings.
- **Use one caller per worker for latency-sensitive work.** Four caller threads at breadth 48 increased clustered p95 from 0.65 ms to 4.72 ms and decreased throughput. The SDK serializes calls. Adding threads to this client does not parallelize the engine.
- **Budget separately for indexing and ingestion.** Exact search scanned 1 million × 384 records at a median of about 1.08 seconds. The 20-query run is a capacity check. It provides no evidence of million-row graph performance.

## How to read the numbers

See [commands and methodology](../README.md). These are single-run synthetic measurements, not service guarantees. Each backend ran separately for the published 10K comparison. No dedicated CPU reservation was used. BloodVector includes the worker and local pipe. FAISS is an exact in-process flat index, Chroma is ephemeral and Qdrant is the Python client's local implementation. They differ in durability, threading and index defaults. Avoid generalizing these numbers to hosted deployments.

The 1M check used the Phase 7 worker before append handling and memory ranking changed. Neither optimization participates in its exact-only path. Other tests used Phase 8. Each run used a fresh temporary database. JSON records include the actual input sizes, query count, versions and individual latencies. Comparisons are valid only for the same dataset and query count. The 100K run used 100 queries and the 1M run used 20. The 10K runs used 200.

## Query measurements

All latency values are milliseconds. Each result links to raw timings.

| Backend | Data | Rows × dim | Queries | Method | Clients | Recall@10 | p50 | p95 | p99 | QPS |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | exact | 1 | 100.00% | 8.268 | 14.297 | 16.945 | 108.11 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | exact | 4 | 100.00% | 38.014 | 72.097 | 101.439 | 99.66 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_16 | 1 | 93.45% | 0.319 | 0.644 | 0.801 | 2,681.82 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_16 | 4 | 93.45% | 2.117 | 3.651 | 4.704 | 1,801.83 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_48 | 1 | 100.00% | 0.415 | 0.651 | 0.818 | 2,235.73 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_48 | 4 | 100.00% | 2.337 | 4.719 | 6.769 | 1,539.29 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_96 | 1 | 100.00% | 0.534 | 1.032 | 1.326 | 1,711.50 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_96 | 4 | 100.00% | 2.763 | 4.990 | 6.494 | 1,379.58 |
| [chroma](chroma-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | chroma | 1 | 100.00% | 1.221 | 2.671 | 3.610 | 708.91 |
| [faiss](faiss-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | faiss | 1 | 100.00% | 0.711 | 1.007 | 1.173 | 1,344.15 |
| [qdrant](qdrant-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | qdrant | 1 | 100.00% | 10.516 | 17.505 | 22.907 | 88.13 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | exact | 1 | 100.00% | 8.406 | 13.222 | 23.093 | 108.93 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | hnsw_16 | 1 | 11.55% | 0.665 | 1.208 | 1.905 | 1,322.92 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | hnsw_48 | 1 | 26.85% | 1.563 | 3.517 | 7.438 | 536.38 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | hnsw_96 | 1 | 41.20% | 2.630 | 7.202 | 9.519 | 298.21 |
| [bloodvector](bloodvector-clustered-10000x768-7919.json) | clustered | 10,000 × 768 | 200 | exact | 1 | 100.00% | 17.563 | 24.339 | 27.644 | 54.04 |
| [bloodvector](bloodvector-clustered-10000x1536-7919.json) | clustered | 10,000 × 1536 | 200 | exact | 1 | 100.00% | 38.471 | 60.941 | 76.476 | 24.40 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | exact | 1 | 100.00% | 86.879 | 121.683 | 176.954 | 10.67 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | hnsw_16 | 1 | 44.50% | 0.699 | 1.012 | 1.297 | 1,373.81 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | hnsw_48 | 1 | 66.60% | 1.285 | 2.139 | 3.076 | 710.02 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | hnsw_96 | 1 | 78.90% | 1.822 | 3.914 | 15.115 | 408.08 |
| [bloodvector](bloodvector-clustered-1000000x384-7919.json) | clustered | 1,000,000 × 384 | 20 | exact | 1 | 100.00% | 1083.781 | 1167.152 | 1180.120 | 0.93 |

## BloodVector resource use

| Data | Rows × dim | Load (s) | Rows/s | Graph build (s) | Worker peak MiB | Total peak MiB | WAL MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| clustered | 10,000 × 384 | 1.98 | 5,048 | 8.7929 | 22.61 | 68.82 | 15.12 |
| uniform | 10,000 × 384 | 0.84 | 11,844 | 17.1729 | 22.61 | 64.73 | 15.12 |
| clustered | 10,000 × 768 | 1.16 | 8,648 | — | 31.28 | 89.36 | 29.77 |
| clustered | 10,000 × 1536 | 1.65 | 6,078 | — | 60.58 | 145.03 | 59.07 |
| clustered | 100,000 × 384 | 10.15 | 9,848 | 144.6719 | 213.72 | 258.47 | 151.34 |
| clustered | 1,000,000 × 384 | 86.57 | 11,551 | — | 1544.00 | 1588.06 | 1514.33 |
