import unittest

import numpy as np
from score import compare, windows


class KLD(unittest.TestCase):
    def test_partition(self):
        p = np.array([[0.6, 0.2, 0.1, 0.1]])
        q = np.array([[0.3, 0.4, 0.25, 0.05]])
        stats, ids, _, tail = compare(np.log(p), np.log(q), [3], 2)
        np.testing.assert_array_equal(ids, [[0, 1]])
        self.assertAlmostEqual(np.exp(tail[0]), 0.2)
        self.assertAlmostEqual(stats[0, 0], np.sum(p * np.log(p / q)))
        self.assertAlmostEqual(
            stats[0, 1], 0.6 * np.log(2) + 0.2 * np.log(0.5) + 0.2 * np.log(2 / 3)
        )
        self.assertAlmostEqual(stats[0, 6], -np.log(0.05))
        self.assertEqual(stats[0, 2], 0)

    def test_repeat_and_ties(self):
        x = np.array([[5000.0, 20.0, 20.0, 19.0]])
        stats, ids, _, _ = compare(x, x, [0], 2)
        np.testing.assert_array_equal(ids, [[0, 1]])
        np.testing.assert_array_equal(stats[0, :5], [0, 0, 1, 1, 0])
        with self.assertRaises(ValueError):
            compare(x, x * np.nan, [0], 2)

    def test_inputs(self):
        self.assertEqual([r["w"] for r in windows()], list(range(20)))
        for r in windows():
            self.assertEqual(len(set(r["positions"])), 512)
            self.assertEqual(r["positions"][-1], len(r["ids"]) - 1)


if __name__ == "__main__":
    unittest.main()
