# Super Roc on Qwen4-35B-A3B

Run `scripts/superroc/build.sh` for the pinned gfx1151 build. The model
directory is `$MODELS/kingjones777/Qwen4-35B-A3B-ROCmFP4-GGUF`, where
`MODELS` defaults to `$HOME/models`. Download the main STRIX_LEAN Q4_0
ROCmFP4 file, the Q8_0 shared-expert overlay, the MTP ROCmFP4 head,
the BF16 mmproj and superroc-recipe.json from the [pinned model pack](https://huggingface.co/kingjones777/Qwen4-35B-A3B-ROCmFP4-GGUF/tree/e296e5dd2d840110d16775e3e856a6000a531d77).
Place [the Agent Q4_K_M DFlash2 drafter](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/tree/d52abbfbc84a6db3ec9b31968b98d56da84a3691)
in that same directory. Check all names against the [recipe](https://github.com/kingjones30/superroc/blob/6800ca99bac30cdbfccb13c11d2398e979b688aa/docs/models/qwen4-35b-a3b/superroc-recipe.json).

```bash
MODE=auto scripts/superroc/benchmark.sh speed
MODE=auto scripts/superroc/benchmark.sh kld
```

The `auto` profile reproduces Claas’s single-session server settings, including
262,144 context, a 10 GiB free-memory floor and high reasoning effort.
The recipe supplies both drafters and five draft tokens. The benchmark
connects directly to the server on loopback. Its raw completion requests
set temperature zero and bypass the chat template, so the server’s sampling
and reasoning defaults do not reproduce an interactive llama-swap chat.
The optional eight-session recipe is outside this profile.

`MODE=ar` keeps the overlay and disables speculation. `MODE=mtp` loads
only the MTP head with two draft tokens. KLD uses the v1 symmetric top-five
lower bound. Keep it separate from v2 and v1 top-20 results.
