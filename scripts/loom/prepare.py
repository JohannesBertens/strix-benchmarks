"""Run the existing raw speed suite in a disposable Loom model copy."""

import json
import os
import shutil
import sys
from pathlib import Path


def prepare(
    src, dst, preset, mode, concurrent, compact=False, small_prefill=False, trial=None
):
    shutil.copytree(src / "program", dst / "program")
    for f in src.iterdir():
        if f.is_file() and f.suffix in (".json", ".loom", ".lock"):
            shutil.copyfile(f, dst / f.name)
    (dst / "parameter").mkdir()
    for f in (src / "parameter").glob("*.gguf"):
        (dst / "parameter" / f.name).symlink_to(f.resolve())
    chat = dst / "program/shared/program/text/qwen3_8/chat.loom"
    v2 = chat.exists()
    if not v2:
        chat = dst / "program/control.loom"
    text = chat.read_text()
    empty = "input_empty_boundary" if v2 else "empty"
    for fn in ("begin", "message", "end"):
        sym = ("text_chat_" + fn + "_v2") if v2 else ("chat_" + fn)
        start = text.index("{", text.index("func.def public @" + sym + "(")) + 1
        end = text.index("\n}", start)
        ret = (
            "%content, %state, %empty, %zero : buffer, i64, buffer, i64"
            if fn == "message"
            else "%empty, %zero : buffer, i64"
        )
        text = (
            text[:start]
            + f"\n  %empty = global.load @{empty} : buffer\n  %zero = scalar.constant 0 : i64\n  func.return {ret}"
            + text[end:]
        )
    chat.write_text(text)
    card = dst / "model.json"
    data = json.loads(card.read_text())
    pre = data["presets"][preset]
    data["presets"] = {preset: pre}
    ex = pre["execution"]
    ex.update(prefix_cache_capacity=0, session_cache_capacity=0)
    if concurrent:
        ex.update(
            rows=16,
            context_capacity=36864
            if os.getenv("WAVE_PROFILE") in ("32k", "control")
            else 5120,
            prefill_capacity=4096,
            max_tokens=4096,
        )
    if trial:
        ex.update(
            rows=8,
            context_capacity=266240 if trial in ("scale1", "scale8") else 36864,
            prefill_capacity=4096,
            max_tokens=4096,
        )
        if trial == "reuse64":
            ex.update(context_capacity=69632)
        if trial in ("reuse", "reuse64"):
            ex.update(prefix_cache_capacity=16)
    if mode == "ar":
        if small_prefill:
            ex.update(rows=4, prefill_capacity=4096)
        ex["draft_depth"] = 0
        if v2:
            ex["continuation_epochs"] = 1
    elif (
        preset == "vision-mtp"
        and mode in ("mtp", "auto", "dflash2")
        and "drafter" in pre["options"]
    ):
        ex.update(draft_depth=3 if mode == "mtp" else 7, prefill_capacity=4096)
        pre["options"]["drafter"] = mode
    if compact:
        ex.update(
            rows=1, context_capacity=262144, prefill_capacity=4096, max_tokens=2048
        )
    card.write_text(json.dumps(data, indent=2))
    return pre


if __name__ == "__main__":
    src, dst, preset, mode, phase = sys.argv[1:]
    pre = prepare(
        Path(src).resolve(),
        Path(dst),
        preset,
        mode,
        phase == "waves",
        os.getenv("COMPACT") == "1" and phase != "waves",
        os.getenv("SMALL_PREFILL") == "1" and phase != "waves",
        phase
        if phase in ("coding", "soak", "reuse", "reuse64", "scale1", "scale8")
        else None,
    )
    (Path(dst).parent / "settings.json").write_text(json.dumps(pre, indent=2))
