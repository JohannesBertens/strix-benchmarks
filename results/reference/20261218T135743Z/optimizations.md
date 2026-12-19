# Where the next run can save time

The [timing breakdown](runtime.md) reconciles the 186 launcher intervals with client timestamps. The scenarios below use measured wall times from this run. They overlap and should be evaluated separately.

## Keep the full protocol for published comparisons

1. Reuse unchanged captures when fresh verification is unnecessary. Key the lookup by engine build, model and tokenizer hashes, target precision, KV configuration, execution settings, fixture hashes and protocol. Require the same teacher and scoring rules for KL. Keep the original run ID and date visible. Repeating the four existing Gufo, CROWN and Ultra targets took about 1 h 31 min and reproduced their original KL means. Those fresh checks were requested here. Retain them for release validation or suspected regressions.
2. Check output lengths immediately after each prompt and confirm the draft path honors the stop policy. The first Brane MTP suite continued after a 79-token result. Detecting it on the first launch would have avoided most of that 25-minute attempt. Keep the failed evidence. The two Loom Q6 failures cost another nine minutes before fixed backing succeeded. Keep that setting for this profile, with separate concurrency validation before using it elsewhere.
3. Investigate upstream llama.cpp prefill first. Nine configurations used 7 h 47 min in total. The two longest fixtures alone took 6 h 25 min on this engine. Compare build, batch size, microbatch size and prompt processing settings one at a time on the same fixtures, then check v2 KL and greedy outputs for any candidate change. A 2× improvement on those two request times would save about 3 h 13 min. This is a scenario, not a measured improvement.
4. Profile Loom’s v2 export. Its five captures took about 3 h 52 min. Test batched teacher-forced extraction on a small set of windows and validate every selected token, probability and tail bucket against the current path before adopting it. Across all ten KL runs, only about 31 seconds elapsed between completed raw and score files.

## Screen changes between full runs

Start with the two short fixtures, then promote candidates for full length and repeat testing. Across the 37 accepted speed suites, all three repeats of both short requests took 19 min 10 s excluding setup. The two longest took 10 h 14 min. Running those long prompts once instead of three times for a screening pass would have skipped 6 h 49 min of request time. Keep screening results separate because they lack the published three-launch ranges and can miss long-context regressions.

Keep cold prompts and a single GPU workload at a time. Prompt reuse is a separate workload. Idle gaps across this entire schedule were about eight minutes, so overlapping GPU jobs would risk comparability for little scheduling gain.
