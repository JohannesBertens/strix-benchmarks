"""Recompute the complete Flash Next KL v2 comparison and verify its provenance."""

import argparse
from pathlib import Path
import json
import sys
from reference_weights import REVISION

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reference"))
from fixtures import V2, sha
from score import compare


def verify(root):
    teacher = root / "teacher/raw.jsonl"
    student = root / "faf/raw.jsonl"
    for path in [teacher, student]:
        manifest = json.loads(path.with_name("manifest.json").read_text())
        if (
            manifest["status"],
            manifest["positions"],
            manifest["fixture"],
            manifest["raw"],
        ) != ("complete", 10240, sha(V2), sha(path)):
            raise ValueError(f"{path}: incomplete or mismatched capture")
        if path == teacher:
            if manifest["revision"] != REVISION or manifest["dtype"] != "bfloat16":
                raise ValueError("Wrong BF16 teacher")
        elif manifest["teacher"] != sha(teacher) or len(manifest["windows"]) != 20:
            raise ValueError("Invalid student projection")
    expected = json.loads((root / "score.json").read_text())
    actual = json.loads(json.dumps(compare(teacher, [f"faf={student}"])))
    if actual != expected:
        raise ValueError("Score does not reproduce")
    score = actual["scores"]["faf"]
    if (score["positions"], score["windows"]) != (10240, 20):
        raise ValueError("Incomplete coverage")
    return score


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(verify(parser.parse_args().root), indent=2))
