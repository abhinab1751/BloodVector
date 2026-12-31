# BloodVector engine

Run `blood check`, `blood lint` and `blood test` here with Blood 0.0.28. Use `blood test --engine vm` for a second execution path.

## Pairwise metrics

Pass two nonempty, equal-length slices of finite f32 values. The engine widens components to f64 before arithmetic and returns f64 results.

| Function | Meaning | Best match |
| --- | --- | --- |
| dot_product | Sum of component products | Highest |
| euclidean_distance | Square root of summed squared differences | Lowest |
| cosine_similarity | Normalized dot product, clamped to [-1, 1] | Highest |
| cosine_distance | One minus cosine similarity | Lowest |

The functions report `VectorError` for mismatched dimensions, empty inputs or nonfinite values. Only cosine rejects zero-length magnitudes (`ZeroNorm`). An all-zero vector is valid for Euclidean distance and dot product.

The [Python fixture](../tests/fixtures/cosine.json) gives expected distances for three orientations. Blood tests mirror those cases. Python does not call the engine yet.

## In-memory collections

Each `Store` owns independent collections for a single trusted local caller. Each collection has a fixed positive dimension and nonempty string IDs. Stored vectors must be finite and nonzero to support cosine search. Reads return copies. All data is discarded when the store is dropped.

```blood
test "store example" {
    let db = Store.new()
    db.create_collection("docs", 2u32)?
    db.insert("docs", "a", [3.0, 4.0])?
    let original = db.get("docs", "a")?
    db.update("docs", "a", [1.0, 0.0])?
    assert original[0] == 3.0
    assert db.count("docs")? == 1
    db.delete("docs", "a")?
    db.drop_collection("docs")?
}
```

Insert rejects duplicate IDs. Update and delete require an existing ID. Validation runs before writes so failed updates preserve the old vector. Dropping a collection discards all of its records. See [store tests](src/store_tests.blood) for error handling.

## Exact search

Call `db.search(collection, query, k)?` to get an owned vector of hits ordered by ascending cosine distance, then ascending string ID. Distances range from 0 (same direction) to 2 (opposite). Results contain the record ID and distance. Use `db.get` to fetch a vector.

```blood
test "nearest document" {
    let db = Store.new()
    db.create_collection("docs", 2u32)?
    db.insert("docs", "north", [0.0, 1.0])?
    db.insert("docs", "east", [1.0, 0.0])?
    let hits = db.search("docs", [2.0, 0.0], 1)?
    assert hits[0].record_id == "east"
    assert hits[0].distance == 0.0
}
```

Search checks the collection and query even for zero K. Queries follow the same dimension, finite-value and nonzero rules as inserted vectors. A valid query returns exactly min(K, collection size) results.

For positive K, the engine scans every vector. A bounded max-heap keeps the best candidates and copies only the winning IDs. For N records, D dimensions and L = min(K, N), worst-case time is O(ND + N log(L + 1)) assuming fixed-size IDs. Candidate storage is O(L). See [ranking and full-sort tests](src/search_tests.blood).
