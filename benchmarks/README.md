# Benchmark plan

Validate rankings against exact search before timing. Start at 10,000 vectors, then 100,000 and 1 million. Use 768 float32 dimensions and k = 10. Record the dataset seed, compiler, hardware, filter selectivity and client count.

Report p50, p95 and p99 latency, throughput, peak memory and recall@10. Separate embedding time from search. Keep raw output in `benchmarks/results/`. No measurements have been published.
