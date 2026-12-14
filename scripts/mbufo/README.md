# MBufo is archived

We paused routine MBufo benchmarks on 14 December 2026 because inference slowed down above 256k tokens (262,144 tokens). The slowdown prompted the cap. The capped run cannot quantify the slowdown beyond it.

The last tested version was 0.48.0. Its [archived recipe](archive/0.48.0/) preserves the Podman build, native logits export, startup parameters and benchmark wrapper. The earlier [0.45.6 recipe](archive/0.45.6/) remains for reference. Neither is in the active suite.

Historical results under `results/mbufo/` include both Q8 and K8V4 cache settings. The retrieval test used a 253,391-token excerpt with a 16-token answer limit. Compare those measurements separately from million-token tests. The AR concurrency runs used eight slots, so sixteen clients queued.

Keep the 262,144-token ceiling in place for any explicitly requested reproduction. Revisit this decision when a release addresses long-context performance.
