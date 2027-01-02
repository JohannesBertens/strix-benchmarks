# Hy4.1 Flash on Strix Halo · January 2

Single-client cold speed using the six shared Hy4.1 prompt bodies. Each Linux build passed a two-prompt screen before three fresh launches. Each launch ran one warm-up followed by six measured requests with temperature zero and a 128-token cap. All 36 measured completions reached 128 tokens. Every measured request and warm-up reported zero cache reuse. Only full runs contribute to the comparison.

The text-only launch uses DFly 2.1, high reasoning, one slot, 262,144 context and a 4,096-token prefill chunk. The benchmark worker resets the prefix cache before each request. The server requires the actual cache count. Shared files are stored once across the internal SSD and external USB disk. Cold refers to prompt reuse. Disk reads and page-cache state can affect first-text latency.

Decode uses 127 tokens divided by first-to-last text time. Prefill divides input tokens by time to first streamed text. Overall rates are medians of the six prompt medians. [Full data and ranges](speed.json).

| Build and run | Decode tok/s | Prefill tok/s | First text, s |
|---|---:|---:|---:|
| [MASTERCLASS](../../hy41/ciru-masterclass/20270102T040138.684602Z/run.json) | 47.89 | 707.81 | 43.22 |
| [CROWN](../../hy41/ciru-crown/20270102T043024.713702Z/run.json) | 40.90 | 699.04 | 43.91 |

| Prompt | Input tokens | MASTERCLASS decode | CROWN decode | MASTERCLASS prefill | CROWN prefill |
|---|---:|---:|---:|---:|---:|
| prose_4k | 3,338 | 54.14 | 42.81 | 492.45 | 380.39 |
| code_4k | 4,270 | 43.18 | 36.75 | 638.64 | 465.63 |
| prose_32k | 28,278 | 52.59 | 47.30 | 747.99 | 735.18 |
| code_32k | 36,329 | 39.90 | 38.98 | 746.95 | 735.94 |
| prose_128k | 114,059 | 52.87 | 46.31 | 712.71 | 703.63 |
| code_128k | 146,670 | 42.62 | 36.55 | 702.91 | 694.45 |
