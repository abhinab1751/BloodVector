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
