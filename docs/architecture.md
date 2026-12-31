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

## Local Python transport

Each Python client starts one Blood executable with its working directory set to the requested database. The BV04 protocol uses private stdin/stdout pipes with one request in flight, 64-bit little-endian frame lengths, UTF-8 identifiers, float32 vectors and float64 distances. The maximum frame payload is 64 MiB. The client serializes calls and never automatically retries writes. The worker owns the directory lock, journal and indexes.

## Agent memory

Blood keeps a separate memory bucket per length-prefixed agent, user and model tuple. The Python client supplies the embedding and current time. The worker filters the bucket before scoring, then retains the top K in a bounded heap and sorts those by score and memory ID. A single journal frame commits each memory with its embedding. Checkpoints rewrite retained memories and drop expired ones in every bucket, using the time the client sends. See [usage and limitations](agent-memory.md).

## Retrieval goals

Accept fixed-size vectors in named collections. Filter by namespace and exclude deleted or expired records. Rank by increasing cosine distance with record ID as the tie breaker. Check the results against the [synthetic fixture](../tests/fixtures/cosine.json).

## Persistence

The current [DiskStore](../engine/README.md#disk-storage) locks one directory, syncs once per write call, commits each batch insert as one journal frame and replays a binary journal at startup. A manual checkpoint atomically replaces the journal with live records. Immutable segments in the target design remain future work.

## Scaling decisions

- Compare opt-in HNSW recall and latency with exact scans. Build after bulk writes. Append-only changes use a bounded exact scan alongside the graph. Updates, deletions and suffix overflow drop the graph for that collection.
- Add a gateway when applications need shared state. Authenticate requests and enforce namespace access at the gateway and worker.
- Add replication for availability. Partition by tenant and namespace when a single node cannot handle the workload. Merge ranked shard results at the coordinator.

These components are planned. Track evidence in the [benchmark plan](../benchmarks/README.md).
