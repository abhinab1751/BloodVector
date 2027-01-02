# Agent memory

Run `python3 scripts/build_worker.py` after upgrading, then `python3 -m pip install -e ./sdk/python` and `python3 examples/agent_memory.py`. The BV04 client rejects older workers. Back up any existing data before upgrading. The current reader accepts earlier vector records. Older binaries cannot replay memory records.

## Share one worker

```python
from bloodvector import AgentMemory, BloodVector

with BloodVector("./data") as db:
    assistant = AgentMemory("assistant", "abhinab", db=db)
    research = AgentMemory("research", "abhinab", db=db)
    key = assistant.remember(
        "I prefer Python for development.",
        metadata={"topic": "coding"},
        importance=0.9,
        ttl_seconds=86400,
    )
    for hit in assistant.recall("Python", top_k=3, filters={"topic": "coding"}):
        print(hit.text, hit.score, hit.memory_id)
    print(research.recall("Python"))  # Separate scope
    assistant.forget(key)
```

One worker owns each directory. For a single scope use `with AgentMemory(agent_id="assistant", user_id="abhinab", path="./data") as memory:` instead. A scope opened with db= borrows the connection. Closing that scope leaves the shared database open.

## Choose an embedding provider

The offline default counts case-folded words in 512 hashed buckets. It needs no model, can collide and cannot reliably associate synonyms.

### Ready-made local model

For recall by meaning, install the optional extra and pass a `LocalEmbedding`. [This example](../examples/semantic_memory.py) compares it with word matching.

```sh
python3 -m pip install 'bloodvector[semantic]'
```

```python
from bloodvector import AgentMemory, LocalEmbedding

with AgentMemory("assistant", "abhinab", path="./data", embed=LocalEmbedding()) as memory:
    memory.remember("I cycle to work every day.")
    print(memory.recall("How do I commute?", top_k=1)[0].text)
```

- The model is [potion-base-8M](https://huggingface.co/minishlab/potion-base-8M), MIT licensed, with 256 dimensions. It runs on the CPU without PyTorch.
- The first `LocalEmbedding()` downloads about 31 MB from Hugging Face into its standard cache. After that it loads from disk without a network. Your text is never uploaded.
- Create one `LocalEmbedding` and share it between scopes, because each one loads its own copy.
- The model ID is set for you and names an exact model revision. Memories saved with the word-matching default stay in their own bucket, so `remember` them again to recall them by meaning.
- It is a small English model that averages word meanings and largely ignores word order and negation, so it still picks a wrong memory sometimes. Ask for several results with `top_k`. Other languages work poorly. Text it does not recognize at all, such as a lone emoji, raises ValueError.

### Your own model

Pass a callable that maps one string to an iterable of finite floats. For example, if you already have a local sentence embedding model loaded as `model`, use

```python
with AgentMemory("assistant", "abhinab", path="./data",
                 embed=lambda text: model.encode(text),
                 model_id="my-local-model-revision-1") as memory:
    memory.remember("I cycle to work.")
    print(memory.recall("How do I commute?"))
```

Use a distinct model ID for each provider, revision and preprocessing scheme. A callable with a `model_id` attribute supplies its own. Switching model IDs selects a separate bucket even at the same dimension. To forget an older memory use its original scope. Only the supplied callable can send text to a provider. Choose it accordingly.

## Retrieval rules

- Text is stripped at the edges. Identical live text and identical metadata in one scope return the first ID without refreshing importance or expiry. Semantic near-duplicates are retained.
- Metadata keys and values are strings. All specified filters must match exactly. Expired memories are excluded before ranking. TTL values are positive seconds. Returned times are Unix seconds with millisecond precision.
- Score is 0.80 × (1 − cosine distance / 2) + 0.15 × importance + 0.05 / (1 + age in days / 7). Importance ranges from zero to one and defaults to 0.5. Higher scores win. Equal scores sort by ID. There is no relevance threshold, so a weak match can appear.
- Recall scans the scoped bucket and keeps the best K eligible rows in a bounded heap, then sorts those results. It does not use HNSW. This version favors small local histories. Raw vector collection operations remain separate.
- Forget returns true for a removed ID and false for an absent ID. Expired memories are hidden from recall at once. Expired and forgotten memories leave the journal at the next `checkpoint()`, called on either AgentMemory or BloodVector. It covers every scope in the database and cannot be undone. Nothing runs it automatically, so call it periodically if you use TTLs. Neither operation promises secure erasure.
- Expiry follows the system clock. To substitute another, pass `clock` to BloodVector, or to an AgentMemory that opens its own path. Scopes sharing a database share its clock.
- Agent and user IDs provide logical separation within a trusted application. They are caller-supplied, not authentication. Text and metadata are stored unencrypted. Use synthetic data for testing.
