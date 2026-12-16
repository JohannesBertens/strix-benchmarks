"""Offline checks for long-context retrieval."""

import unittest

from multi_needle import assess, build
from tokenizers import Tokenizer


class Retrieval(unittest.TestCase):
    def test_scoring(self):
        meta = {
            "key": "12345678 23456789 34567890",
            "codes": {"a": "12345678", "b": "23456789", "c": "34567890"},
        }
        self.assertTrue(assess(meta, meta["key"] + "\n")["exact"])
        wrong = assess(meta, "34567890 23456789 12345678")
        self.assertTrue(wrong["found"])
        self.assertFalse(wrong["ordered"])
        self.assertFalse(assess(meta, "012345678 23456789 34567890")["found"])
        self.assertFalse(assess(meta, "answer " + meta["key"])["exact"])
        self.assertTrue(assess({"key": "abc"}, "abc")["exact"])

    def test_lengths(self):
        tok = Tokenizer.from_file("data/tokenizer.json")
        keys = set()
        for size in (256, 512, 1024):
            text, meta = build(tok, size)
            self.assertLessEqual(abs(meta["tokens"] - size * 1024 + 1024), 32)
            self.assertTrue(all(text.count(k) == 1 for k in meta["codes"].values()))
            keys.add(meta["key"])
        self.assertEqual(len(keys), 3)


if __name__ == "__main__":
    unittest.main()
