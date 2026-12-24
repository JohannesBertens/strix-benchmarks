"""Instrument the original single-row target head in a private Loom package."""

import json
import shutil
import sys
from pathlib import Path


def prepare(src, dst, *, ciru=False):
    dst.mkdir(parents=True)
    shutil.copytree(src / "program", dst / "program")
    shutil.copyfile(src / "tokenizer.json", dst / "tokenizer.json")
    card = json.loads((src / "model.json").read_text())
    if ciru:
        # Ciru ships an opt-in FP32 export of the full target projection.
        for name in ("llm_config.json", "weights.loom"):
            shutil.copyfile(src / name, dst / name)
        card["variants"]["gguf"]["services"]["chat"]["config"]["llm.logits"] = True
        preset = card["presets"]["chat"]
    else:
        card["model"]["origin"]["llm.logits"] = False
        preset = card["presets"]["chat-1m"]
    card["presets"] = {"chat-1m": preset}
    preset["execution"].update(
        rows=1,
        context_capacity=32768,
        prefill_capacity=2048,
        max_tokens=2048,
        prefix_cache_capacity=0,
        session_cache_capacity=0,
        draft_depth=0,
        continuation_epochs=1,
    )
    (dst / "model.json").write_text(json.dumps(card, indent=2))

    if ciru:
        return

    def edit(file, old, new):
        path = dst / "program" / file
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(f"{path}: expected exactly one {old}")
        path.write_text(text.replace(old, new))

    edit(
        "nc_prepare.loom",
        "%output_bytes = scalar.muli %packet_capacity, %word_bytes : i64",
        "%output_bytes = scalar.constant 1081344 : i64",
    )
    # Skip candidate screening. Compute every Q8 output dot product before sampling.
    edit(
        "nc_epoch.loom",
        "scf.if %use_t1_q4 {",
        """%full_head = index.cmp ult, %max_out, %max_out : index
  scf.if %full_head {""",
    )
    edit(
        "nc_chat_util.loom",
        "  buffer.copy %options[%o0], %state[%dst], %stride",
        """  %policy = buffer.view %state[%dst] : buffer -> view<3xi64>
  %zero = scalar.constant 0 : i64
  view.store %zero, %policy[0] : i64, view<3xi64>
  view.store %zero, %policy[1] : i64, view<3xi64>
  view.store %zero, %policy[2] : i64, view<3xi64>""",
    )
    anchor = (
        "    %tok = func.call @nc_categorical_f32_minp(%c262144, %logits, %logit_off,"
    )
    edit(
        "kernel/nc_packet.loom",
        anchor,
        """    %region = index.constant 32768 : offset
    %src_logits = buffer.view %logits[%logit_off] : buffer -> view<262144xf32>
    %out_logits = buffer.view %outputs[%region] : buffer -> view<262144xf32>
    %step = index.constant 256 : index
    scf.for %j = [%tid to %c262144 step %step] {
      %col = index.assume %j [range(%j, 0, 262143)] : index
      %value = view.load %src_logits[%col] : view<262144xf32> -> f32
      view.store %value, %out_logits[%col] : f32, view<262144xf32>
    }
"""
        + anchor,
    )


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
