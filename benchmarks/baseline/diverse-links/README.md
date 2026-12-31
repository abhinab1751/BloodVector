# HNSW recall with diverse links

31 December 2026 · Linux x86-64 virtual machine, 4 cores · Blood 0.0.28 release worker · Python 3.13.18 · NumPy 2.6.0

**At 100K rows recall@10 is 96.9% at ef_search 128 and 94.7% at 96**, up from 78.9% at 96. The query set is the same as in the [original baseline](../README.md). Two changes produce this. Full link lists now drop redundant neighbors instead of the farthest one, and the default ef_construction is 200 instead of 80.

The graph takes longer to build. On this machine the 100K build took 146 seconds before the change and 297 to 321 seconds after it. Worker memory peaked at 252 MiB, up from 215 MiB. Other benchmarks ran on the machine at times, so treat the latencies as approximate.

Uniform random data stays hard to search approximately. Recall at breadth 96 is 49.1% at 10K rows, up from 41.2%. Use exact search or validate on your own embeddings.

## Query measurements

All latency values are milliseconds. Each result links to raw timings.

| Backend | Data | Rows × dim | Queries | Method | Clients | Recall@10 | p50 | p95 | p99 | QPS |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | exact | 1 | 100.00% | 9.045 | 11.660 | 14.540 | 107.23 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_16 | 1 | 93.35% | 0.778 | 0.948 | 1.129 | 1,271.28 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_48 | 1 | 99.90% | 1.270 | 1.739 | 2.562 | 790.54 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_96 | 1 | 100.00% | 1.879 | 2.862 | 3.398 | 517.13 |
| [bloodvector](bloodvector-clustered-10000x384-7919.json) | clustered | 10,000 × 384 | 200 | hnsw_128 | 1 | 100.00% | 2.190 | 3.241 | 4.654 | 434.91 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | exact | 1 | 100.00% | 9.809 | 13.976 | 15.755 | 97.19 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | hnsw_16 | 1 | 13.95% | 0.914 | 1.379 | 1.521 | 1,088.17 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | hnsw_48 | 1 | 31.50% | 2.007 | 2.940 | 3.444 | 489.17 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | hnsw_96 | 1 | 49.10% | 2.664 | 3.990 | 5.325 | 358.72 |
| [bloodvector](bloodvector-uniform-10000x384-7919.json) | uniform | 10,000 × 384 | 200 | hnsw_128 | 1 | 58.15% | 3.372 | 5.090 | 5.550 | 284.19 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | exact | 1 | 100.00% | 77.193 | 98.353 | 131.068 | 12.35 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | hnsw_16 | 1 | 52.40% | 1.073 | 1.375 | 1.621 | 890.38 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | hnsw_48 | 1 | 84.20% | 1.970 | 3.012 | 3.841 | 481.85 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | hnsw_96 | 1 | 94.70% | 2.555 | 3.745 | 4.253 | 377.34 |
| [bloodvector](bloodvector-clustered-100000x384-7919.json) | clustered | 100,000 × 384 | 100 | hnsw_128 | 1 | 96.90% | 2.529 | 3.673 | 4.793 | 367.18 |

## BloodVector resource use

| Data | Rows × dim | Load (s) | Rows/s | Graph build (s) | Worker peak MiB | Total peak MiB | WAL MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| clustered | 10,000 × 384 | 2.73 | 3,668 | 34.9889 | 27.30 | 81.80 | 15.12 |
| uniform | 10,000 × 384 | 3.50 | 2,861 | 32.6976 | 27.42 | 86.87 | 15.12 |
| clustered | 100,000 × 384 | 34.08 | 2,934 | 321.1204 | 251.57 | 306.74 | 151.34 |
