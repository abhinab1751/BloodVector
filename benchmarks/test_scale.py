"""Test the benchmarking logic independently of the native engine."""
import unittest

import numpy as np

from scale import dataset, local_data, measure, reference


class ScaleTests(unittest.TestCase):
    def test_block_reference_matches_full_sort(self):
        for mode in ["uniform", "clustered"]:
            queries, blocks = dataset(4103, 17, 15, 7919, mode)
            truth = reference(queries, blocks)
            q, second = dataset(4103, 17, 15, 7919, mode)
            np.testing.assert_equal(queries, q)
            corpus = np.concatenate([x for _, x in second]).astype(np.float64)
            for query, expected in zip(q, truth):
                scores = (corpus @ query) / np.linalg.norm(corpus, axis=1)
                self.assertEqual(set(np.argsort(scores)[-10:]), expected)

    def test_local_data_normalizes_and_rejects_bad_vectors(self):
        queries, blocks = local_data(np.array([[3., 4.]]), np.array([[0., 5.]]))
        np.testing.assert_allclose(queries, [[0., 1.]])
        np.testing.assert_allclose(next(blocks)[1], [[0.6, 0.8]])
        with self.assertRaises(ValueError):
            local_data(np.ones((1, 2)), np.zeros((1, 2)))

    def test_recall_uses_unique_ids(self):
        truth = [set(range(10))] * 12
        result = measure(lambda _: list(range(1, 11)), list(range(12)), truth, 2)
        self.assertEqual(result["recall_at_10"], 0.9)
        self.assertEqual(len(result["latency_ms"]), 12)
        with self.assertRaises(ValueError):
            measure(lambda _: [0] * 10, list(range(12)), truth, 1)


if __name__ == "__main__":
    unittest.main()
