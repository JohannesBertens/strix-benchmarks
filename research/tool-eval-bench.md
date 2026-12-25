# Tool Eval Bench on Strix Halo

Research snapshot, 24 December 2026.

“ToolEval hardmode included” most likely refers to [Tool Eval Bench](https://github.com/SeraphimSerapis/tool-eval-bench). Confirm the version and scenario count before comparing a quoted score. The project tests local chat endpoints with simulated tools. A deterministic evaluator grades the resulting exchanges. A model can select the right function and still lose credit for missing arguments, unsafe actions or an incorrect final answer.

| Suite | Scenarios | Available points if all graded |
|---|---:|---:|
| Standard | 69 | 138 |
| Hard Mode only | 40 | 80 |
| Standard with Hard Mode | 109 | 218 |

The [Hard Mode guide](https://github.com/SeraphimSerapis/tool-eval-bench/blob/main/docs/hard-mode.md) distinguishes `--hardmode` from `--hardmode-only`. For example, TC-71 requires clarification when a contact lookup returns multiple people. TC-109 requires discovering omitted billing rows and reconciling records in a strict JSON format. A single scenario can require many calls, so 109 scenarios does not imply 109 inference requests.

## Interpreting a result

The [project README](https://github.com/SeraphimSerapis/tool-eval-bench) and [methodology](https://github.com/SeraphimSerapis/tool-eval-bench/blob/main/docs/methodology.md) describe two points for passing, one for partial credit and zero for failure. The overall score is the share of available points. Compute the combined score by summing points and denominators across both sets. Infrastructure exclusions can change the denominator. Report graded coverage, safety warnings and any rating cap separately.

For a local comparison, pin the same release and scenarios, seed, trials, turn limit, generation settings and tool definitions. Record chat template and tool parser versions. Use the same tool-capable endpoint configuration throughout. Check for tool calls emitted as plain text and invalid arguments. Such failures can reflect the serving stack. A sensible report shows standard, hard and combined scores side by side, separate from the five-task accuracy mean. No Strix Halo runtime was measured for this research note.
