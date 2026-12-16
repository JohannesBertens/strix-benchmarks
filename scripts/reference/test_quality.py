"""Offline v2 regression tests. No production weights or server needed."""

import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

import long_context
import torch
from fixtures import V2, build, inputs, sha
from generate import forward, map_ple
from native import project_dump
from repeat import pair
from score import VOCAB, kl, read, score
from selected import project
from student import V2_ENGINES, exporter_for, prefix_rows
from transformers import Qwen4MoeConfig, Qwen4MoeForConditionalGeneration


class Quality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        cls.doc = {"w": 1, "positions": [1, 3], "ids": [2, 1, 7, VOCAB - 1]}
        cls.digest = sha(V2)
        cls.lp = torch.zeros(VOCAB).log_softmax(0)
        cls.teacher = project(cls.doc, 1, cls.lp, cls.digest)

    def test_long_context(self):
        docs, digest = long_context.build()
        self.assertEqual(
            digest, "92cc790aa265ba5ab423f2491d590337f314c00b7961a7acfe28c7455feca807"
        )
        self.assertEqual(long_context.build(pilot=True)[1], long_context.PILOT)
        self.assertEqual(docs[0]["ids"][-128:], inputs(V2)[0]["ids"][-128:])
        self.assertEqual(len(docs), 6)
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw.jsonl"
            with raw.open("w") as stream:
                for doc in docs:
                    self.assertEqual(
                        doc["ids"][-128:], docs[doc["w"] % 2]["ids"][-128:]
                    )
                    for pos in doc["positions"]:
                        row = {
                            **self.teacher,
                            "w": doc["w"],
                            "fixture": digest,
                            "position": pos,
                            "target": doc["ids"][pos],
                        }
                        print(json.dumps(row), file=stream)
            results = long_context.compare(raw, raw)["results"]
            self.assertEqual(len(results), 6)
            self.assertTrue(
                all(r["mean"] == 0 and r["positions"] == 128 for r in results)
            )
            with self.assertRaises(ValueError):
                read(raw, docs)

    def test_repeat(self):
        key = (1, 1)
        t = {key: self.teacher}
        a = project(self.doc, 1, self.lp, self.digest, self.teacher)
        x = self.lp.double().clone()
        x[7] += 3
        b = project(self.doc, 1, x.log_softmax(0), self.digest, self.teacher)
        self.assertEqual(pair(t, t, t)["mean"], 0)
        result = pair({key: a}, {key: b}, t)
        self.assertEqual(result, pair({key: b}, {key: a}, t))
        self.assertGreater(result["mean"], 0)
        self.assertEqual(result["changed_top1"], 1)
        self.assertEqual(result["changed_on_confident_teacher"], 0)
        with self.assertRaises(ValueError):
            pair(t, {key: dict(b, ids=b["ids"][::-1])}, t)

    def test_lab_spool(self):
        unpack = exporter_for("strix-lab").unpack
        with tempfile.TemporaryDirectory() as root:
            src = Path(root) / "spool"
            out = Path(root) / "rows"
            header = struct.pack("<8sQQQII", b"TMLLOG01", VOCAB, 1, 2, 4, 9)
            payload = struct.pack("<IQ", 4, 0) + bytes(4 * VOCAB)
            valid = header + payload + struct.pack("<8sQ", b"TMLEOF01", 1)
            src.write_bytes(valid)
            unpack(src, out, [4, 9])
            self.assertEqual(out.stat().st_size, 4 * VOCAB)
            for i, (data, ids) in enumerate(
                [
                    (valid, [9, 4]),
                    (valid[:-1], [4, 9]),
                    (valid + b"x", [4, 9]),
                    (valid[:512], [4, 9]),
                ]
            ):
                src.write_bytes(data)
                with self.assertRaises(ValueError):
                    unpack(src, Path(root) / str(i), ids)

    def test_managed_exporters(self):
        for engine in V2_ENGINES - {"halogen"}:
            with self.subTest(engine=engine):
                self.assertTrue(callable(exporter_for(engine).dump))
        for engine in ("fastasfuck", "superroc"):
            with self.assertRaises(ValueError):
                exporter_for(engine)

    def test_independent_prefixes(self):
        doc = {"w": 1, "positions": [1, 3], "ids": [2, 1, 7, 9]}
        teacher = {
            (1, p): project(doc, p, self.lp, self.digest) for p in doc["positions"]
        }
        for engine, width in [("loom", 248077), ("crucible", VOCAB)]:
            with tempfile.TemporaryDirectory() as d:
                work = Path(d)
                (work / "rows").mkdir()
                for i, target in enumerate([1, 9]):
                    x = torch.zeros(width)
                    x[target] = 2
                    with (work / "rows" / f"{i}.bin").open("xb") as f:
                        if engine == "loom":
                            f.write(struct.pack("<8sII16x", b"mbuflgt1", width, 1))
                        x.numpy().tofile(f)
                raw = work / "raw.jsonl"
                prefix_rows(engine, work, [doc], raw, teacher)
                rows = read(raw, [doc])
                self.assertEqual([r["top1"] for r in rows.values()], [1, 9])
                self.assertAlmostEqual(
                    rows[1, 1]["target_lp"], 2 - math.log(width - 1 + math.exp(2))
                )
                (work / "rows/0.bin").write_bytes(b"bad")
                with self.assertRaises(ValueError):
                    prefix_rows(engine, work, [doc], work / "bad", teacher)

    def test_mapped_ple(self):
        module = torch.nn.Module()
        module.ple = torch.nn.Module()
        module.ple.ngram_embedding = torch.nn.Embedding(256, 128, dtype=torch.bfloat16)
        original = module.ple.ngram_embedding.weight.detach().clone()
        with tempfile.TemporaryDirectory() as d:
            map_ple(module, d)
        self.assertTrue(torch.equal(original, module.ple.ngram_embedding.weight))

    def test_windows(self):
        docs = inputs(V2)
        self.assertEqual(list(build()), docs)
        self.assertEqual(len(docs), 20)
        for doc in docs:
            positions = doc["positions"]
            self.assertEqual(len(set(positions)), 512)
            self.assertEqual(positions, sorted(positions))
            self.assertEqual((positions[0], positions[-1]), (256, len(doc["ids"]) - 1))

    def test_partition(self):
        t = self.teacher
        self.assertEqual(t["ids"], list(range(200)))
        self.assertEqual(kl(t, t), 0)
        s = torch.zeros(VOCAB)
        s[-1] = math.log(VOCAB)
        row = project(self.doc, 1, s.log_softmax(0), self.digest, t)
        self.assertEqual(row["top1"], VOCAB - 1)
        p = 200 / VOCAB
        q = 200 / (2 * VOCAB - 1)
        self.assertAlmostEqual(
            kl(t, row),
            p * math.log(p / q) + (1 - p) * math.log((1 - p) / (1 - q)),
            places=7,
        )
        # When the student's top 200 exclude all selected IDs, still gather their real values.
        s[-200:] = 50
        row = project(self.doc, 1, s.log_softmax(0), self.digest, t)
        self.assertLess(row["lp"][0], -50)
        for bad in [
            {"ids": t["ids"][::-1]},
            {"lp": t["lp"][:-1]},
            {"lp": [float("nan")] * 201},
        ]:
            with self.assertRaises(ValueError):
                kl(t, row | bad)

    def test_dump_and_coverage(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rows.bin"
            logits = torch.zeros((3, VOCAB))
            logits[0, 1] = 30
            logits[1, 2] = 30
            logits[2, -1] = 30
            logits.numpy().tofile(path)
            refs = {(1, p): self.teacher for p in (1, 3)}
            rows = list(project_dump(path, self.doc, refs, self.digest, 0))
            self.assertEqual([r["top1"] for r in rows], [1, VOCAB - 1])
            self.assertAlmostEqual(rows[1]["target_lp"], 0, places=7)
            for records in [
                rows[:1],
                rows + rows,
                [rows[0] | {"target": 2}, rows[1]],
                rows,
            ]:
                path.write_text("".join(json.dumps(r) + "\n" for r in records))
                if records == rows:
                    loaded = read(path, [self.doc])
                    self.assertEqual(score(refs, loaded)["positions"], 2)
                else:
                    with self.assertRaises(ValueError):
                        read(path, [self.doc])

    def test_causal_alignment(self):
        torch.manual_seed(0)
        text = {
            "vocab_size": 512,
            "bos_token_id": 1,
            "eos_token_id": 2,
            "hidden_size": 64,
            "num_hidden_layers": 2,
            "layer_types": ["linear_attention", "full_attention"],
            "num_attention_heads": 2,
            "num_key_value_heads": 1,
            "num_experts": 2,
            "num_experts_per_tok": 1,
            "moe_intermediate_size": 32,
            "shared_expert_intermediate_size": 32,
            "hc_lowrank": 16,
            "linear_num_key_heads": 1,
            "linear_num_value_heads": 2,
            "linear_key_head_dim": 32,
            "linear_value_head_dim": 32,
            "head_dim": 256,
            "rope_parameters": {
                "mrope_interleaved": True,
                "mrope_section": [11, 11, 10],
                "partial_rotary_factor": 0.25,
                "rope_theta": 10000000.0,
                "rope_type": "default",
            },
        }
        vision = {
            "hidden_size": 64,
            "out_hidden_size": 64,
            "num_heads": 2,
            "depth": 1,
            "intermediate_size": 64,
        }
        config = Qwen4MoeConfig(
            text_config=text, vision_config=vision, attn_implementation="eager"
        )
        model = Qwen4MoeForConditionalGeneration(config).eval()
        ids = list(range(4, 24))
        positions = [8, 9, 15, 19]
        with torch.inference_mode():
            full = (
                model(input_ids=torch.tensor([ids]), use_cache=False)
                .logits[0]
                .log_softmax(-1)
            )
            for batch, chunk in [(1, 0), (2, 0), (1, 8)]:
                rows = list(forward(model, ids, positions, batch, chunk))
                self.assertEqual([p for p, _ in rows], positions)
                for p, lp in rows:
                    torch.testing.assert_close(lp, full[p - 1], rtol=1e-4, atol=1e-4)


if __name__ == "__main__":
    unittest.main()
