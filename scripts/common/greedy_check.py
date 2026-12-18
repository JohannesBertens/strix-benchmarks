"""Audit greedy text against the matching AR target on the six speed fixtures."""

import argparse
import json
from pathlib import Path

from benchmark import rows
from matrix import CASES, load, require, speed
from tokenizers import Tokenizer


def read_capture(profile, stamp, mode, tokenizer):
    engine = profile["engine"]
    directory = Path("results", engine, stamp)
    meta = load(directory / "run.json")
    require(
        meta["engine"] == engine
        and meta["version"] == profile["version"]
        and meta["mode"] == mode
        and not meta["attached"]
        and meta["phases"]["speed"] == "complete",
        directory,
    )
    folder = directory / "speed"
    require(speed(folder, engine)["zero"] == 18, directory)
    if engine == "loom":
        for i in range(1, 4):
            settings = load(folder / f"run-{i}" / "settings.json")
            require(
                (settings["execution"]["draft_depth"] == 0) == (mode == "ar"), directory
            )
    records = rows(folder / "speed.jsonl")
    for record in records:
        text = record["text"]
        ids = tokenizer.encode(text, add_special_tokens=False).ids
        require(
            len(ids) == record["output_tokens"]
            and "\ufffd" not in text
            and tokenizer.decode(ids, skip_special_tokens=False) == text,
            directory,
        )
        record["ids"] = ids
    return meta, records


def compare_ids(reference, candidate):
    differences = [
        i
        for i, (a, b) in enumerate(zip(reference, candidate, strict=True), 1)
        if a != b
    ]
    return {
        "equal_positions": len(reference) - len(differences),
        "first_difference": differences[0] if differences else None,
    }


def normalize(meta, key):
    path = meta["options"].get(key)
    if path and key == "LOOM_MODEL":
        return path.split("/.cache/")[-1].removeprefix(".cache/")
    return path


def compare(profile, ar, tokenizer):
    original, targets = read_capture(profile, ar, "ar", tokenizer)
    speculative, outputs = read_capture(
        profile, profile["speed"], profile["mode"], tokenizer
    )
    require(original["speed_protocol"] == speculative["speed_protocol"], ar)
    for key in [
        "LOOM_MODEL",
        "QUANT",
        "KV",
        "CRUCIBLE_MODEL",
        "HALOGEN_MODELS",
        "HALOGEN_IMAGE",
        "MODELS",
    ]:
        require(normalize(original, key) == normalize(speculative, key), ar)
    cases = []
    for i, name in enumerate(CASES):
        a, b = targets[i::6], outputs[i::6]
        pairs = [compare_ids(x["ids"], y["ids"]) for x, y in zip(a, b, strict=True)]
        cases.append(
            {
                "case": name,
                "input": a[0]["input_tokens"],
                "ar_unique": len({x["text"] for x in a}),
                "speculative_unique": len({x["text"] for x in b}),
                "pairs": pairs,
            }
        )
    stats = {}
    if all(
        r.get("draft_tokens") is not None and r.get("draft_accepted") is not None
        for r in outputs
    ):
        proposed = sum(r["draft_tokens"] for r in outputs)
        accepted = sum(r["draft_accepted"] for r in outputs)
        require(0 <= accepted <= proposed and proposed > 0, profile["speed"])
        stats = {
            "proposed": proposed,
            "accepted": accepted,
            "acceptance": accepted / proposed,
        }
    return {
        "name": profile["name"],
        "engine": profile["engine"],
        "speed": profile["speed"],
        "ar": ar,
        "cases": cases,
        **stats,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    top = load(folder / "matrix.json")[:10]
    refs = load(folder / "ar-runs.json")
    require(set(refs) == {r["speed"] for r in top}, folder)
    tokenizer = Tokenizer.from_file("data/tokenizer.json")
    table = [compare(p, refs[p["speed"]], tokenizer) for p in top]
    (folder / "greedy.json").write_text(json.dumps(table, indent=2) + "\n")
    lines = [
        "# Greedy agreement with autoregressive decoding",
        "",
        "Each profile uses three fresh launches with the same six speed prompts, greedy decoding and 128 output tokens. The prose/code pairs span 3,669–5,079, 31,269–43,441 and 126,126–175,533 input tokens. We compare launch 1 with launch 1 and so on. Shared targets reuse the same AR evidence.",
        "",
        "The API records text. We re-tokenize it with the pinned tokenizer, require exact round trips and check the server token count. Positions are one-based. Once a pair diverges, subsequent tokens have different histories. This checks observed output equivalence only. It cannot certify every greedy continuation, explain the cause of divergence or verify internal draft choices.",
        "",
        "Length columns count identical completions out of six. Stable counts prompts with identical text on all three launches, shown as AR / speculative out of six each. Acceptance pools reported draft counts. A dash means no first difference or no reported acceptance data. The [per-launch results](greedy.json) give the first difference for each pair.",
        "",
        "| Profile | AR evidence | Short | Medium | Long | Equal positions / 2,304 | Earliest difference | Stable | Acceptance |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for row in table:
        base = f"../../{row['engine']}/"
        cells = [
            f"[{row['name']}]({base}{row['speed']}/speed/speed.jsonl)",
            f"[AR]({base}{row['ar']}/speed/speed.jsonl)",
        ]
        cases = row["cases"]
        pairs = [p for c in cases for p in c["pairs"]]
        cells.extend(
            str(sum(p["first_difference"] is None for p in pairs[i : i + 6]))
            for i in (0, 6, 12)
        )
        cells.append(str(sum(p["equal_positions"] for p in pairs)))
        cells.append(
            str(
                min(
                    (p["first_difference"] for p in pairs if p["first_difference"]),
                    default="—",
                )
            )
        )
        cells.append(
            " / ".join(
                str(sum(c[key] == 1 for c in cases))
                for key in ("ar_unique", "speculative_unique")
            )
        )
        cells.append(f"{row['acceptance']:.1%}" if "acceptance" in row else "—")
        lines.append("| " + " | ".join(cells) + " |")
    (folder / "greedy.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
