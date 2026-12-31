# BloodVector architecture proposal

The first release targets one database directory per local worker. Independent installations share no infrastructure.

```mermaid
flowchart TD
    A[Python SDK] -->|Private pipes| B[Blood worker]
    B --> C[Query planner]
    B --> D[Single writer]
    C --> E[Committed snapshot]
    D --> F[Write-ahead log]
    F -->|After sync| E
    E -->|Checkpoint| G[Immutable segments]
    C --> G
```

## First milestone

Accept fixed-size vectors in named collections. Filter by namespace and exclude deleted or expired records. Rank by increasing cosine distance with record ID as the tie breaker. Check the results against the [synthetic fixture](../tests/fixtures/cosine.json).

## Persistence

Lock the directory for a single writer. Sync each log batch and publish the update before acknowledging it. On restart, load the latest valid checkpoint and replay subsequent complete batches. Test recovery before recommending persistent use.

## Scaling decisions

- Profile exact scans before introducing HNSW. Compare approximate recall against exact results.
- Add a gateway when applications need shared state. Authenticate requests and enforce namespace access at the gateway and worker.
- Add replication for availability. Partition by tenant and namespace when a single node cannot handle the workload. Merge ranked shard results at the coordinator.

These components are planned. Track evidence in the [benchmark plan](../benchmarks/README.md).
