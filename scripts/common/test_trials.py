"""CPU checks for grading, workload identity and concurrent timing."""

import json
import unittest

from greedy_check import compare_ids
from tokenizers import Tokenizer
from trial_inputs import SIZES, TASKS, coding, grade, scaling
from trials import percentile, summarize


class TrialTests(unittest.TestCase):
    def test_scoring(self):
        for i, task in enumerate(TASKS):
            answer = task["answer"]
            if task["kind"] == "edit":
                answer = {"line": answer["line"]}
            self.assertTrue(grade(i, json.dumps(answer)))
            self.assertFalse(grade(i, "explanation\n" + json.dumps(answer)))
            self.assertFalse(grade(i, "{}"))
            self.assertIn(task["source"], coding(i))
        self.assertTrue(grade(1, json.dumps({"line": TASKS[1]["answer"]["alt"]})))
        self.assertFalse(
            grade(2, json.dumps({"line": "return min(reported, default=None)"}))
        )

    def test_endpoint_and_size(self):
        tokenizer = Tokenizer.from_file("data/tokenizer.json")
        batches = scaling(tokenizer, 8)
        for size in SIZES:
            self.assertEqual(len(set(batches[size])), 8)
            for i, text in enumerate(batches[size]):
                self.assertEqual(
                    len(tokenizer.encode(text, add_special_tokens=False).ids),
                    size * 1024,
                )
                self.assertTrue(text.endswith(batches[4][i][len("Run G0.\n") :]))

    def test_overlap(self):
        rows = [
            {
                "start": 0,
                "first": t,
                "ttft": t,
                "last": t + 2,
                "end": t + 3,
                "output_tokens": 5,
                "cached": 0,
            }
            for t in (1, 2, 6)
        ]
        s = summarize(rows)
        self.assertEqual(s["peak"], 2)
        self.assertEqual(s["decode"], 12 / 7)
        self.assertEqual(s["end_to_end"], 15 / 9)
        self.assertEqual(percentile(range(1, 101), 0.99), 99)

    def test_disagreement(self):
        self.assertEqual(
            compare_ids([1, 2, 3], [1, 5, 3]),
            {"first_difference": 2, "equal_positions": 2},
        )
        self.assertIsNone(compare_ids([1], [1])["first_difference"])
        with self.assertRaises(ValueError):
            compare_ids([1, 2], [1])


if __name__ == "__main__":
    unittest.main()
