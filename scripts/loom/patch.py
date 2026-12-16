"""Add a single-row Gufo ABI 2 readback to a private Flash Next package copy."""

import json
import shutil
import sys
from pathlib import Path

src, dst = map(Path, sys.argv[1:3])
dst.mkdir()
shutil.copytree(src / "program", dst / "program")
for f in src.glob("*.json*"):
    shutil.copyfile(f, dst / f.name)


def edit(file, changes):
    p = dst / "program" / file
    s = p.read_text()
    for a, b in changes:
        if s.count(a) != 1:
            raise ValueError((file, a, s.count(a)))
        s = s.replace(a, b)
    p.write_text(s)


edit(
    "prepare.loom",
    [
        (
            "%output_bytes = scalar.muli %packet_capacity, %word_bytes : i64",
            "%output_bytes = scalar.constant 1026048 : i64",
        )
    ],
)
# Ciru Super computes sampling extrema during projection. Export the
# already computed logits without replacing the sampler's fused partials.
sample = "kernel.launch @flash_next_sample[%count]"
export = (
    "@flash_next_sample_extrema[%count](%epoch, %logits, %partials) : [index](buffer, buffer, buffer)",
    "@flash_next_sample_extrema[%count](%epoch, %logits, %partials, %outputs) : [index](buffer, buffer, buffer, buffer)",
)
if (
    "@flash_next_project_logits_extrema[%count]"
    in (dst / "program/head.loom").read_text()
):
    export = (
        sample,
        """%export_scratch = buffer.alloca<global> align(256) %partial_bytes : buffer
  kernel.launch @flash_next_sample_extrema[%count](%epoch, %logits, %export_scratch, %outputs) : [index](buffer, buffer, buffer, buffer)
  """
        + sample,
    )
edit(
    "head.loom",
    [
        (
            "} launch(%epoch: buffer, %logits: buffer, %partials: buffer) {",
            "} launch(%epoch: buffer, %logits: buffer, %partials: buffer, %export: buffer) {",
        ),
        export,
        (
            "      %id = index.cast %candidate : index to i32\n      %key = func.call @sampling_key",
            """      scf.if %live {
        %region = index.constant 32768 : offset
        %out_view = buffer.view %export[%region] : buffer -> view<248320xf32>
        %col = index.assume %candidate [range(%candidate, 0, 248319)] : index
        view.store %value, %out_view[%col] : f32, view<248320xf32>
      }
      %id = index.cast %candidate : index to i32
      %key = func.call @sampling_key""",
        ),
    ],
)
p = dst / "model.json"
m = json.loads(p.read_text())
preset = m["presets"][sys.argv[3]]
mode = sys.argv[4] if len(sys.argv) > 4 else "ar"
if mode not in ("ar", "mtp", "auto", "dflash2"):
    raise ValueError(mode)
# Only this isolated single-row preset can use our fixed-size output layout.
m["presets"] = {sys.argv[3]: preset}
ex = preset["execution"]
ex.update(
    rows=1,
    context_capacity=32768,
    prefill_capacity=2048,
    draft_depth=0 if mode == "ar" else ex["draft_depth"],
    continuation_epochs=1,
    prefix_cache_capacity=0,
    session_cache_capacity=0,
    max_tokens=2048,
)


def visit(d):
    if isinstance(d, dict):
        if "flash_next.image_inputs" in d:
            d["llm.logits"] = False
        else:
            for v in d.values():
                visit(v)


if mode != "ar":
    if "drafter" in preset.get("options", {}):
        preset["options"]["drafter"] = mode
        ex["draft_depth"] = 3 if mode == "mtp" else 7
    else:
        expected = "dflash2" if "dflash" in preset["variant"] else "mtp"
        if mode != expected:
            raise ValueError(f"{sys.argv[3]} uses {expected}, requested {mode}")
    if ex["draft_depth"] == 0:
        raise ValueError("use a draft-capable preset")
visit(m)
p.write_text(json.dumps(m, indent=2))
# Gufo only sends 16 bytes. Set a neutral greedy policy in the 24-byte record.
edit(
    "shared/program/text/qwen3_8/chat.loom",
    [
        (
            "  buffer.copy %options[%origin], %state[%target], %stride",
            """  %policy = buffer.view %state[%target] : buffer -> view<3xi64>
  %zero = scalar.constant 0 : i64
  view.store %zero, %policy[0] : i64, view<3xi64>
  view.store %zero, %policy[1] : i64, view<3xi64>
  view.store %zero, %policy[2] : i64, view<3xi64>""",
        )
    ],
)
# The hybrid package also calls the original kernel for screening.
head = dst / "program/head.loom"
s = head.read_text()
if mode != "ar" or "@flash_next_sample_extrema[%screen_rows]" in s:
    original = (src / "program/head.loom").read_text()
    i = original.index("kernel.def @flash_next_sample_extrema(")
    j = original.index("\n}\n", i) + 2
    s = s.replace(
        "kernel.def @flash_next_sample_extrema(",
        original[i:j] + "\n\nkernel.def @kld_flash_next_sample_extrema(",
    )
    head.write_text(
        s.replace(
            "@flash_next_sample_extrema[%count]",
            "@kld_flash_next_sample_extrema[%count]",
        )
    )

# Verify uses a small internal predictions buffer. It must keep its original
# head even when the preset enables drafting. This tool only calls prefill.
if mode != "ar":
    i = original.index("command.def public @flash_next_output_head(")
    j = original.index("\n}\n", i) + 2
    plain = original[i:j].replace("@flash_next_output_head(", "@plain_output_head(")
    head.write_text(head.read_text() + "\n" + plain + "\n")
    verify = dst / "program/verify.loom"
    verify.write_text(
        verify.read_text().replace("@flash_next_output_head(", "@plain_output_head(")
    )
    # The known-only suffix publishes feedback in the first bytes of slot 5.
    # Preserve the temporary predictions and send logits separately.
    s = head.read_text()
    i = s.index("command.def public @flash_next_output_head(")
    j = s.index("\n}\n", i) + 2
    known = (
        s[i:j]
        .replace("@flash_next_output_head(", "@known_output_head(")
        .replace("%outputs: buffer) {", "%outputs: buffer, %dump: buffer) {")
        .replace(
            "%partials, %outputs) : [index](buffer, buffer, buffer, buffer)",
            "%partials, %dump) : [index](buffer, buffer, buffer, buffer)",
            1,
        )
    )
    head.write_text(s + "\n" + known + "\n")
    v = verify.read_text()
    decl = next(
        l for l in v.splitlines() if l.startswith("command.decl @plain_output_head")
    )
    suffix = "command.def public @flash_next_verify_known_suffix("
    start = v.index(suffix)
    end = v.index("\n}\n", start)
    (call,) = [
        line for line in v[start:end].splitlines() if "@plain_output_head(" in line
    ]
    if "%predictions)" not in call:
        raise ValueError("unexpected predictions buffer")

    new = (
        call.replace("@plain_output_head", "@known_output_head").replace(
            "%predictions)", "%predictions, %results)"
        )[:-1]
        + ", buffer)"
    )
    v = v[:start] + v[start:end].replace(call, new) + v[end:]
    v = v.replace(
        decl,
        decl
        + "\n"
        + decl.replace("@plain_output_head", "@known_output_head")[:-1]
        + ", %dump: buffer)",
    )
    verify.write_text(v)
    edit(
        "ple_control.loom",
        [
            (
                "@execute_7(%target_stage, %residual, %metadata, %origins, %state, %tokens, %committed, %results)",
                "@execute_7(%target_stage, %residual, %metadata, %origins, %state, %tokens, %committed, %outputs)",
            )
        ],
    )
    edit(
        "shared/program/text/qwen3_8/epoch.loom",
        [
            (
                "@feedback(%feedback_slot, %results,",
                "@feedback(%feedback_slot, %outputs,",
            )
        ],
    )
