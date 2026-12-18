# Concurrency through eight clients

Rows follow [single-request rank](report.md). Each cell gives aggregate decode in tokens/s and the minimum peak number of overlapping response streams. Each load uses the same four fixtures for eight requests of up to 512 tokens each. C2 runs four waves, C4 runs two and C8 runs one. A single C8 wave cannot establish the significance of small differences.

Links open the scored captures. The [full table](concurrency.json) includes end-to-end throughput, median time to first text and prompt cache reporting. Unknown cache counts stay separate from confirmed hits.

| Profile | C2 | C4 | C8 | Cache hits / unknown (of 24) |
|---|---:|---:|---:|---:|
| [Crucible EXL3 DFlash2](../../crucible/20261218T075850.329545Z/waves/scores.jsonl) | 128.6 (2/2) | 153.9 (4/4) | 161.1 (8/8) | 0 / 0 |
| [Halogen HT4 MTP](../../halogen/20261218T080040.660687Z/waves/scores.jsonl) | 135.0 (2/2) | 163.2 (4/4) | 204.1 (8/8) | 0 / 0 |
| [Ciru Super DFlash2](../../loom/20261218T080302.461406Z/waves/scores.jsonl) | 154.9 (2/2) | 185.5 (4/4) | 212.9 (8/8) | 0 / 0 |
| [Ciru MASTERCLASS DFlash2](../../loom/20261218T080458.840965Z/waves/scores.jsonl) | 130.6 (2/2) | 163.0 (4/4) | 168.6 (8/8) | 0 / 0 |
| [Crucible EXL3 MTP](../../crucible/20261218T080701.337708Z/waves/scores.jsonl) | 125.0 (2/2) | 162.8 (4/4) | 184.8 (8/8) | 0 / 0 |
| [Ciru Super MTP](../../loom/20261218T080847.969316Z/waves/scores.jsonl) | 165.3 (2/2) | 192.1 (4/4) | 212.1 (8/8) | 0 / 0 |
| [Ciru MASTERCLASS MTP](../../loom/20261218T081040.735412Z/waves/scores.jsonl) | 156.3 (2/2) | 186.4 (4/4) | 182.6 (8/8) | 0 / 0 |
| [Loom UD-Q4_K_XL DFlash2](../../loom/20261218T081229.281766Z/waves/scores.jsonl) | 123.4 (2/2) | 158.8 (4/4) | 167.0 (8/8) | 0 / 0 |
| [CiruHalo Fast102 MTP](../../loom/20261218T081424.266372Z/waves/scores.jsonl) | 139.8 (2/2) | 140.3 (4/4) | 170.6 (8/8) | 0 / 0 |
| [Loom UD-Q4_K_XL Auto](../../loom/20261218T081618.027271Z/waves/scores.jsonl) | 123.1 (2/2) | 155.3 (4/4) | 165.9 (8/8) | 0 / 0 |
