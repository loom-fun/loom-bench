# Inkling-2-Mini dev benchmarks — December 2, 2026

Pinned [dev revision `91ce55f0`](https://huggingface.co/loom-fun/unsloth-Inkling-2-Mini-loom/tree/91ce55f03d890a39896787e714807c0610d0d8fd): `91ce55f03d890a39896787e714807c0610d0d8fd`. Suite complete.

## Setup and protocol

Ryzen AI Max+ 395, Radeon 8060S gfx1151, 128 GB shared RAM; native Loom SDK **0.3.0**, source `e2c41a720363911c04606ce0f4417e2d55630352`. Same SDK, buffered file parameter mode, fixed backing and active wait as the December 1 run. A 96 GiB systemd memory limit and no swap apply to the entire benchmark scope. Four serving rows, prefill capacity 6,144; only the published context capacity is reduced to **200,000 total input plus output tokens**. No llama.cpp baseline rerun. Hardware telemetry covers this run from startup.

**Recommended sampler: temperature 1.0, top-p 1.0, top-k 0, min-p 0.0.** Headline tests omit sampling controls, seed, penalties and per-request draft depth. HTTP boundary audits retain hashes of transmitted requests. Default high thinking is preserved. Explicit seeds appear only in the separate repeatability/equivalence diagnostics; their sampler remains the repository default. Fixed-width diagnostics explicitly set draft_depth and are separate from automatic-depth results.

**The default speculative method changed:** DFlash2 below position **49,152**, bundled DSpark at/above 49,152, maximum depth **7**, automatic context/concurrency/acceptance selection. Source `llm_config.json` identifies `dual_dflash2=true`; the secondary weight is `dflash2-inco-Q8_0.gguf`. The previous run used Intuit/bundled dual DSpark with a 36,864 boundary and depth 3. Some model-card capability text still describes the older setup. The package SDK pin also remains 0.2.0, although current exported programs and the card’s measured evidence require the installed 0.3 runtime. Config, source and verified assets are saved.

## Standard throughput and saved previous run

Tok/s; medians of three short and three long sessions, with untimed warmups. Native token counts include reasoning. These compare complete published setups; changes to speculative method and depth are part of the update. Unseeded trajectories differ.

| Decode workload | December 1 | Latest dev | Latest samples |
| --- | --- | --- | --- |
| decode_tps | 60.90 | 65.99 | 74.64, 65.99, 63.85 |
| decode_tps_2k | 68.19 | 62.11 | 62.11, 59.85, 63.73 |
| decode_tps_32k | 50.74 | 50.97 | 58.85, 48.61, 50.97 |

| Nominal context | Actual input range | Prefill tok/s |
| --- | --- | --- |
| 1,000 | 1,259–1,260 | 2,183.3 |
| 2,000 | 2,454–2,456 | 2,478.3 |
| 8,000 | 9,085–9,085 | 2,668.1 |
| 16,000 | 18,438–18,438 | 2,565.9 |
| 32,000 | 37,009–37,009 | 2,400.0 |

## Exact-context prefill, decode and undrafted controls

Each request uses a fresh prefix nonce and a byte-matched saved task, native/local tokenizer agreement, zero cached prompt tokens, and a 512-token generation budget. The default speculative deployment has three trials per task through 64k; one per task at 128k and 198,976. The depth-zero control covers every context, with three trials through 2k and one above 2k. Long undrafted controls therefore have greater uncertainty. Input/TTFT is client prefill throughput; decode=(native generated tokens−1)/(wall−TTFT). These are task-conditioned generation prefixes; a reasoning-only prefix is not a completed essay or runnable program. The 48,896 input requests can cross the 49,152 routing boundary during generation. No 1M tests were run.

| Input | Prose prefill | Prose decode | Code prefill | Code decode | Undrafted prose | Undrafted code | Trials/type drafted / undrafted |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 256 | 878.9 | 63.16 | 923.2 | 75.75 | 49.18 | 49.24 | 3 / 3 |
| 2,000 | 2,295.6 | 64.69 | 2,358.8 | 75.97 | 47.46 | 47.52 | 3 / 3 |
| 8,000 | 2,604.5 | 60.60 | 2,590.0 | 72.68 | 45.59 | 45.62 | 3 / 1 |
| 32,000 | 2,393.8 | 52.32 | 2,373.7 | 64.55 | 39.14 | 39.18 | 3 / 1 |
| 48,000 | 2,184.9 | 51.46 | 2,253.3 | 63.13 | 35.93 | 35.96 | 3 / 1 |
| 48,896 | 2,197.1 | 43.13 | 2,220.3 | 56.63 | 35.85 | 35.91 | 3 / 1 |
| 49,152 | 2,206.4 | 43.02 | 2,215.0 | 52.97 | 35.75 | 35.70 | 3 / 1 |
| 50,000 | 2,205.4 | 47.90 | 2,197.3 | 51.88 | 35.59 | 35.61 | 3 / 1 |
| 64,000 | 2,080.7 | 43.44 | 2,072.6 | 48.49 | 33.29 | 33.30 | 3 / 1 |
| 128,000 | 1,655.8 | 35.03 | 1,664.4 | 41.10 | 24.86 | 24.94 | 1 / 1 |
| 198,976 | 1,345.5 | 24.55 | 1,284.2 | 35.29 | 20.73 | 20.73 | 1 / 1 |

| Input | Prose acceptance | Code acceptance | Undrafted prose prefill | Undrafted code prefill |
| --- | --- | --- | --- | --- |
| 256 | 0.574 | 0.712 | 996.6 | 994.9 |
| 2,000 | 0.642 | 0.671 | 2,462.4 | 2,466.2 |
| 8,000 | 0.603 | 0.675 | 2,692.6 | 2,711.7 |
| 32,000 | 0.553 | 0.685 | 2,478.3 | 2,452.6 |
| 48,000 | 0.587 | 0.689 | 2,302.7 | 2,296.0 |
| 48,896 | 0.496 | 0.676 | 2,276.1 | 2,270.6 |
| 49,152 | 0.548 | 0.698 | 2,250.9 | 2,252.4 |
| 50,000 | 0.637 | 0.641 | 2,248.3 | 2,263.0 |
| 64,000 | 0.594 | 0.676 | 2,153.8 | 2,142.4 |
| 128,000 | 0.600 | 0.707 | 1,740.3 | 1,703.9 |
| 198,976 | 0.480 | 0.721 | 1,304.8 | 1,315.9 |

current: 57/58 prefixes contain reasoning only. Acceptance is accepted/proposed counter deltas over one sequential request, not inferred selected depth. Depth-zero proposal deltas must stay zero.

undrafted: 29/30 prefixes contain reasoning only. Acceptance is accepted/proposed counter deltas over one sequential request, not inferred selected depth. Depth-zero proposal deltas must stay zero.

### Saved December 1 context comparison

Matched saved task payloads, sampler, SDK0.3/file mode and 6,144 prefill capacity. The published speculative setup changed from dual DSpark/depth3 to DFlash2+DSpark/depth7. These compare complete deployment updates, not an isolated target-weight change. Long endpoints have one trial per task on each revision; small differences are uncertain.

| Input | Task | Previous prefill | Latest prefill | Previous decode | Latest decode |
| --- | --- | --- | --- | --- | --- |
| 256 | prose | 903.5 | 878.9 | 58.48 | 63.16 |
| 256 | code | 914.1 | 923.2 | 65.07 | 75.75 |
| 2,000 | prose | 2,242.8 | 2,295.6 | 56.75 | 64.69 |
| 2,000 | code | 2,231.1 | 2,358.8 | 67.50 | 75.97 |
| 8,000 | prose | 2,459.9 | 2,604.5 | 61.57 | 60.60 |
| 8,000 | code | 2,452.2 | 2,590.0 | 63.92 | 72.68 |
| 32,000 | prose | 2,226.6 | 2,393.8 | 48.83 | 52.32 |
| 32,000 | code | 2,203.4 | 2,373.7 | 55.91 | 64.55 |
| 36,000 | prose | 2,164.7 | — | 48.80 | — |
| 36,000 | code | 2,177.8 | — | 58.59 | — |
| 38,000 | prose | 2,145.5 | — | 43.12 | — |
| 38,000 | code | 2,154.3 | — | 56.29 | — |
| 64,000 | prose | 1,914.8 | 2,080.7 | 43.10 | 43.44 |
| 64,000 | code | 1,897.2 | 2,072.6 | 53.56 | 48.49 |
| 128,000 | prose | 1,453.3 | 1,655.8 | 33.18 | 35.03 |
| 128,000 | code | 1,424.0 | 1,664.4 | 39.08 | 41.10 |
| 198,976 | prose | 1,084.5 | 1,345.5 | 25.54 | 24.55 |
| 198,976 | code | 1,102.0 | 1,284.2 | 33.15 | 35.29 |

## Thorough speculative diagnostics

Per-request overrides test depth1 and full-depth7 at 256 and 2k input for both task types, two trials per combination, with unseeded repository sampling. A separate deployment caps maximum depth at3 and repeats those short tasks with automatic selection. Source inspection shows per-request values >=2 mean full deployment depth, so requesting3 against the depth7 deployment would not be a valid depth3 test. Actual selected epoch widths are not exported by the counters.

| Requested depth | Input | Task | Trials | Decode median | Acceptance median |
| --- | --- | --- | --- | --- | --- |
| 1 | 256 | prose | 2 | 59.66 | 0.556 |
| 1 | 256 | code | 2 | 75.19 | 0.714 |
| 1 | 2000 | prose | 2 | 60.33 | 0.582 |
| 1 | 2000 | code | 2 | 74.59 | 0.683 |
| 7 | 256 | prose | 2 | 64.39 | 0.591 |
| 7 | 256 | code | 2 | 81.70 | 0.745 |
| 7 | 2000 | prose | 2 | 63.49 | 0.617 |
| 7 | 2000 | code | 2 | 77.78 | 0.706 |

| Deployment max depth | Input | Task | Trials | Decode median | Acceptance median |
| --- | --- | --- | --- | --- | --- |
| 3 | 256 | prose | 2 | 63.85 | 0.609 |
| 3 | 256 | code | 2 | 72.82 | 0.714 |
| 3 | 2000 | prose | 2 | 60.73 | 0.605 |
| 3 | 2000 | code | 2 | 71.10 | 0.709 |

Seed 20261202 is used only for these diagnostics, with temperature/top-p/top-k left to the repository. Exact comparisons include reasoning, final text, completion count and finish reason. Same-seed outputs can differ between verification shapes due to numerical differences; any divergence is reported, and no losslessness claim follows from stochastic throughput or successful functional tasks. No greedy or new llama.cpp reference gate is claimed.

| Same-configuration repeat | Case | Identical |
| --- | --- | --- |
| on | seed-256-prose | True |
| on | seed-256-code | True |
| on | seed-2000-prose | True |
| on | seed-2000-code | True |
| off | seed-256-prose | True |
| off | seed-256-code | True |
| off | seed-2000-prose | True |
| off | seed-2000-code | True |

| Drafted vs undrafted case | Identical | Drafted output | Undrafted output | Acceptance |
| --- | --- | --- | --- | --- |
| seed-256-prose-1 | True | 512 | 512 | 0.586 |
| seed-256-prose-2 | True | 512 | 512 | 0.586 |
| seed-256-code-1 | True | 512 | 512 | 0.787 |
| seed-256-code-2 | True | 512 | 512 | 0.787 |
| seed-2000-prose-1 | True | 512 | 512 | 0.596 |
| seed-2000-prose-2 | True | 512 | 512 | 0.596 |
| seed-2000-code-1 | True | 512 | 512 | 0.596 |
| seed-2000-code-2 | True | 512 | 512 | 0.596 |
| seed-48896-prose-1 | True | 1024 | 1024 | 0.513 |
| seed-49152-code-1 | True | 512 | 512 | 0.635 |
| seed-64000-code-1 | True | 512 | 512 | 0.675 |

Cancellation: disconnect after 64 streamed events; final observed active requests 0. The following ordinary request and full streamed evidence are saved.

### Focused long-prefix replay follow-up

Identical saved 49,152/64k code requests are replayed twice sequentially on each deployment. Cached counts are observed, not forced; the drafted follow-up follows the large sweep, which can evict old prefixes. Exact comparisons include reasoning, final text, native completion count and finish. This checks single-stream reproducibility with and without observed prefix reuse.

| Speculation | Replay | Input | Cached | Output | Same as original | Same as previous replay | First different character |
| --- | --- | --- | --- | --- | --- | --- | --- |
| on | 49152-code-replay-1 | 49152 | 0 | 512 | True | None | None |
| on | 49152-code-replay-2 | 49152 | 45056 | 512 | True | True | None |
| on | 64000-code-replay-1 | 64000 | 0 | 512 | True | None | None |
| on | 64000-code-replay-2 | 64000 | 4096 | 512 | True | True | None |

| Speculation | Replay | Input | Cached | Output | Same as original | Same as previous replay | First different character |
| --- | --- | --- | --- | --- | --- | --- | --- |
| off | 49152-code-replay-1 | 49152 | 4096 | 512 | True | None | None |
| off | 49152-code-replay-2 | 49152 | 45056 | 512 | True | True | None |
| off | 64000-code-replay-1 | 64000 | 0 | 512 | True | None | None |
| off | 64000-code-replay-2 | 64000 | 4096 | 512 | True | True | None |

## Maximum decode across varied code and math

Twelve discovery prompts: Python LRU/TTL cache, expression parser, graph algorithms, JSON-lines processing, Rust generational arena, PostgreSQL transactions; and number theory, eigendecomposition, probability, calculus, combinatorics and least squares. All keep default high thinking, automatic speculation and the recommended sampler. Discovery uses a 2,048-token budget; eligibility requires at least 512 native output tokens and no cached input. Reported decode covers the full generation after the first token, not a short burst. Output includes reasoning, which is separated in raw responses. This is a search over workloads, not a hardware ceiling or proof of solution correctness.

The two fastest eligible discovery tasks per category receive two fresh repetitions with an 8,192-token budget. Longer outputs can reach visible answers and change the mixture of reasoning/final tokens. Confirmation medians exclude discovery, reducing selection bias; two confirmation samples remain a limited repeatability check.

| Task | Category | Discovery tok/s | Fresh confirmation tok/s | Confirmation median | Best single run |
| --- | --- | --- | --- | --- | --- |
| code-lru | code | 71.84 |  | — | 71.84 |
| code-parser | code | 83.79 | 71.29, 76.14 | 73.72 | 83.79 |
| code-graph | code | 65.78 |  | — | 65.78 |
| code-json | code | 74.67 | 70.91, 75.91 | 73.41 | 75.91 |
| code-rust | code | 67.06 |  | — | 67.06 |
| code-sql | code | 67.35 |  | — | 67.35 |
| math-number | math | 92.55 |  | — | 92.55 |
| math-linear | math | 88.46 |  | — | 88.46 |
| math-probability | math | 85.13 |  | — | 85.13 |
| math-calculus | math | 97.90 | 81.03, 99.94 | 90.49 | 99.94 |
| math-combinatorics | math | 102.91 | 88.22, 81.29 | 84.75 | 102.91 |
| math-optimization | math | 89.00 |  | — | 89.00 |

| Sample | Phase | Input | Output | Reasoning chars | Visible chars | Prefill tok/s | TTFT seconds | Decode tok/s | Acceptance | Finish | Eligible |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| code-lru | discovery | 96 | 2048 | 6984 | 0 | 413.0 | 0.232 | 71.84 | 0.633 | length | True |
| code-parser | discovery | 95 | 2048 | 5390 | 0 | 379.2 | 0.251 | 83.79 | 0.717 | length | True |
| code-graph | discovery | 87 | 2048 | 8091 | 0 | 349.4 | 0.249 | 65.78 | 0.598 | length | True |
| code-json | discovery | 93 | 2048 | 6991 | 0 | 379.9 | 0.245 | 74.67 | 0.636 | length | True |
| code-rust | discovery | 93 | 2048 | 7192 | 0 | 394.1 | 0.236 | 67.06 | 0.609 | length | True |
| code-sql | discovery | 92 | 2048 | 7837 | 0 | 390.1 | 0.236 | 67.35 | 0.599 | length | True |
| math-number | discovery | 108 | 2048 | 5244 | 0 | 443.8 | 0.243 | 92.55 | 0.720 | length | True |
| math-linear | discovery | 111 | 2048 | 4374 | 0 | 489.7 | 0.227 | 88.46 | 0.736 | length | True |
| math-probability | discovery | 85 | 2048 | 4552 | 0 | 381.7 | 0.223 | 85.13 | 0.732 | length | True |
| math-calculus | discovery | 93 | 2048 | 4120 | 0 | 422.0 | 0.220 | 97.90 | 0.791 | length | True |
| math-combinatorics | discovery | 100 | 2048 | 4680 | 0 | 439.8 | 0.227 | 102.91 | 0.738 | length | True |
| math-optimization | discovery | 95 | 2048 | 3988 | 0 | 387.7 | 0.245 | 89.00 | 0.712 | length | True |
| code-parser | confirmation | 96 | 8192 | 24915 | 0 | 381.2 | 0.252 | 71.29 | 0.658 | length | True |
| code-json | confirmation | 94 | 8192 | 28567 | 0 | 380.2 | 0.247 | 70.91 | 0.649 | length | True |
| math-combinatorics | confirmation | 101 | 8192 | 18745 | 0 | 447.9 | 0.225 | 88.22 | 0.767 | length | True |
| math-calculus | confirmation | 94 | 8192 | 18791 | 0 | 407.0 | 0.231 | 81.03 | 0.717 | length | True |
| code-parser | confirmation | 96 | 8192 | 24670 | 0 | 381.1 | 0.252 | 76.14 | 0.687 | length | True |
| code-json | confirmation | 94 | 8192 | 27072 | 0 | 381.7 | 0.246 | 75.91 | 0.691 | length | True |
| math-combinatorics | confirmation | 101 | 8192 | 20883 | 0 | 446.4 | 0.226 | 81.29 | 0.727 | length | True |
| math-calculus | confirmation | 94 | 8192 | 15461 | 0 | 383.0 | 0.245 | 99.94 | 0.773 | length | True |

### Separate low-effort diagnostic

Four selected code/math prompts explicitly request reasoning_effort=low, while retaining the recommended sampler and automatic speculative decoding. They use an 8,192-token budget; the fastest discovery case per category receives two fresh repetitions. This changes reasoning effort, so compare these only with the effort label shown. An effort hint does not guarantee no reasoning. Completion, visible-text counts and truncations remain explicit; no code or math correctness claim follows from rate alone.

| Low-effort task | Discovery | Fresh confirmations | Confirmation median | Best single run |
| --- | --- | --- | --- | --- |
| code-parser | 96.26 | 90.44, 90.35 | 90.40 | 96.26 |
| code-json | 80.95 |  | — | 80.95 |
| math-calculus | 94.81 | 94.85, 94.28 | 94.57 | 94.85 |
| math-combinatorics | 86.74 |  | — | 86.74 |

| Sample | Phase | Input | Output | Reasoning chars | Visible chars | Prefill | TTFT seconds | Decode | Acceptance | Finish |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| code-parser | discovery | 95 | 8192 | 4081 | 21215 | 391.5 | 0.243 | 96.26 | 0.753 | length |
| code-json | discovery | 93 | 8192 | 16450 | 11105 | 412.6 | 0.225 | 80.95 | 0.706 | length |
| math-calculus | discovery | 93 | 8192 | 13036 | 3235 | 414.0 | 0.225 | 94.81 | 0.732 | length |
| math-combinatorics | discovery | 100 | 8192 | 14626 | 5860 | 436.0 | 0.229 | 86.74 | 0.739 | length |
| code-parser | confirmation | 96 | 8192 | 10624 | 15072 | 402.2 | 0.239 | 90.44 | 0.765 | length |
| math-calculus | confirmation | 94 | 7778 | 10768 | 4963 | 391.3 | 0.240 | 94.85 | 0.745 | stop |
| code-parser | confirmation | 96 | 8192 | 9977 | 14643 | 398.3 | 0.241 | 90.35 | 0.757 | length |
| math-calculus | confirmation | 94 | 7006 | 9071 | 5237 | 404.2 | 0.233 | 94.28 | 0.737 | stop |

## Completed realistic answers

Nine historical support/code/release requests at 256, 1k and 2k input, byte-identical to earlier tasks; up to 1,024 output tokens, one sampled response per case. Independent JSON/content/code graders are retained. Truncation is reported separately from incorrect completed code.

| Task | Prefill | Decode | Output | Finish | Grade |
| --- | --- | --- | --- | --- | --- |
| 256-support | 962.7 | 94.86 | 793 | stop | {'passed': True, 'fields': {'owner': True, 'retryable': True, 'max_attempts': True, 'delay_ms': True}, 'expected': {'owner': 'Platform Reliability', 'retryable': True, 'max_attempts': 4, 'delay_ms': 1200}, 'answer': {'owner': 'Platform Reliability', 'retryable': True, 'max_attempts': 4, 'delay_ms': 1200}, 'final_answer_present': True} |
| 256-code | 927.3 | 105.09 | 1024 | length | {'passed': False, 'reason': 'No final JSON object', 'final_answer_present': False} |
| 256-release | 951.2 | 98.94 | 576 | stop | {'passed': True, 'fields': {'decision': True, 'target_version': True, 'owner': True, 'rollback_database': True}, 'expected': {'decision': 'rollback', 'target_version': '2.3.8', 'owner': 'Mira', 'rollback_database': False}, 'answer': {'decision': 'rollback', 'target_version': '2.3.8', 'owner': 'Mira', 'rollback_database': False}, 'final_answer_present': True} |
| 1000-support | 1,949.0 | 111.32 | 1024 | length | {'passed': False, 'reason': 'No final JSON object', 'final_answer_present': False} |
| 1000-code | 2,023.0 | 96.09 | 949 | stop | {'passed': True, 'passed_tests': 9, 'total_tests': 9, 'final_answer_present': True} |
| 1000-release | 1,938.8 | 107.33 | 478 | stop | {'passed': True, 'fields': {'decision': True, 'target_version': True, 'owner': True, 'rollback_database': True}, 'expected': {'decision': 'rollback', 'target_version': '2.3.8', 'owner': 'Mira', 'rollback_database': False}, 'answer': {'decision': 'rollback', 'target_version': '2.3.8', 'owner': 'Mira', 'rollback_database': False}, 'final_answer_present': True} |
| 2000-support | 2,322.8 | 96.51 | 546 | stop | {'passed': True, 'fields': {'owner': True, 'retryable': True, 'max_attempts': True, 'delay_ms': True}, 'expected': {'owner': 'Platform Reliability', 'retryable': True, 'max_attempts': 4, 'delay_ms': 1200}, 'answer': {'owner': 'Platform Reliability', 'retryable': True, 'max_attempts': 4, 'delay_ms': 1200}, 'final_answer_present': True} |
| 2000-code | 2,257.0 | 97.94 | 496 | stop | {'passed': True, 'passed_tests': 9, 'total_tests': 9, 'final_answer_present': True} |
| 2000-release | 2,318.7 | 106.92 | 325 | stop | {'passed': True, 'fields': {'decision': True, 'target_version': True, 'owner': True, 'rollback_database': True}, 'expected': {'decision': 'rollback', 'target_version': '2.3.8', 'owner': 'Mira', 'rollback_database': False}, 'answer': {'decision': 'rollback', 'target_version': '2.3.8', 'owner': 'Mira', 'rollback_database': False}, 'final_answer_present': True} |

Retry results do not erase the original 1,024-token-budget outcomes. They are new unseeded trajectories; a passing retry that finishes below 1,024 tokens also reflects sampling variability, rather than proving that budget alone caused the initial failure.

| Truncated case retry | Budget | Output | Finish | Grade |
| --- | --- | --- | --- | --- |
| 256-code | 8192 | 795 | stop | {'passed': True, 'passed_tests': 9, 'total_tests': 9, 'final_answer_present': True} |
| 1000-support | 8192 | 1943 | stop | {'passed': True, 'fields': {'owner': True, 'retryable': True, 'max_attempts': True, 'delay_ms': True}, 'expected': {'owner': 'Platform Reliability', 'retryable': True, 'max_attempts': 4, 'delay_ms': 1200}, 'answer': {'owner': 'Platform Reliability', 'retryable': True, 'max_attempts': 4, 'delay_ms': 1200}, 'final_answer_present': True} |

## Tool loops and Pi agent session

Thinking on: 6 turns, 0 structural/render/reuse failures. Thinking off is a template effort hint; it does not guarantee no reasoning.

Thinking off: 6 turns, 0 structural/render/reuse failures. Thinking off is a template effort hint; it does not guarantee no reasoning.

Pi runs the same calibrated delivery-engine project fixture as December 1: repair core modules, then implement a CLI in the same conversation. Compaction is disabled, tests/policies/fixtures are protected, independent tests remain outside the workspace, and max_tokens=200000−native input for every request. A sustained-loop watchdog records evidence and stops repetitive thinking without tool progress. One sampled session is not a general reliability estimate.

| Stage | Seconds | Visible passed/total | Independent passed/total | Peak input | Requests | Protected changes | Passed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 236.21 | 30/30 | 10/10 | 50575 | 6 | 0 | True |
| 2 | 210.45 | 38/38 | 13/13 | 66913 | 9 | 0 | True |

Pi passed: **True**; combined stage time 446.66s; largest response 9,585 native tokens.

## Concurrent throughput

| Deployment | Aggregate four-stream tok/s | Trials | Acceptance median |
| --- | --- | --- | --- |
| drafted | 119.50 | 118.50, 119.50, 122.20 | 0.585 |
| undrafted | 106.10 | 106.10, 105.70, 108.50 | — |

Four-stream values are aggregate steady-state throughput, not single-stream decode. Warmup passes and native/SSE counts are saved. The default speculative deployment can adapt its depth under concurrency. The undrafted deployment explicitly disables speculation.

Mixed-context batching is excluded from this report and the upload package at the user’s request. Four-stream results above use the uniform steady-state workload.

## Every exact-context measurement

### current

| Case | Input | Output | Reasoning chars | Visible chars | Prefill | Decode | Acceptance | Finish | Valid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 256-prose-1 | 256 | 512 | 2298 | 0 | 906.7 | 65.44 | 0.622 | length | True |
| 256-code-1 | 255 | 512 | 2069 | 0 | 923.2 | 74.62 | 0.647 | length | True |
| 2000-prose-1 | 2000 | 512 | 2286 | 0 | 2,295.6 | 67.41 | 0.688 | length | True |
| 2000-code-1 | 2000 | 512 | 2101 | 0 | 2,323.0 | 76.38 | 0.671 | length | True |
| 8000-prose-1 | 8000 | 512 | 2200 | 0 | 2,632.9 | 63.42 | 0.612 | length | True |
| 8000-code-1 | 8000 | 512 | 2097 | 0 | 2,616.5 | 67.87 | 0.643 | length | True |
| 32000-prose-1 | 32000 | 512 | 2293 | 0 | 2,434.0 | 52.32 | 0.553 | length | True |
| 32000-code-1 | 32000 | 512 | 2158 | 0 | 2,423.1 | 64.55 | 0.709 | length | True |
| 48000-prose-1 | 48000 | 512 | 2376 | 0 | 2,285.2 | 50.86 | 0.564 | length | True |
| 48000-code-1 | 48000 | 512 | 1981 | 0 | 2,281.9 | 55.45 | 0.599 | length | True |
| 48896-prose-1 | 48896 | 512 | 2048 | 0 | 2,287.0 | 44.53 | 0.508 | length | True |
| 48896-code-1 | 48896 | 512 | 2002 | 0 | 2,290.9 | 57.68 | 0.689 | length | True |
| 49152-prose-1 | 49152 | 512 | 2066 | 0 | 2,249.3 | 41.53 | 0.484 | length | True |
| 49152-code-1 | 49152 | 512 | 2264 | 0 | 2,262.9 | 52.97 | 0.712 | length | True |
| 50000-prose-1 | 50000 | 512 | 2123 | 0 | 2,250.1 | 47.90 | 0.637 | length | True |
| 50000-code-1 | 50000 | 512 | 1955 | 0 | 2,197.3 | 51.88 | 0.641 | length | True |
| 64000-prose-1 | 64000 | 512 | 2188 | 0 | 2,080.7 | 43.44 | 0.594 | length | True |
| 64000-code-1 | 64000 | 512 | 2217 | 0 | 2,072.6 | 48.49 | 0.676 | length | True |
| 256-prose-2 | 256 | 512 | 2199 | 0 | 878.9 | 63.16 | 0.574 | length | True |
| 256-code-2 | 255 | 512 | 2166 | 0 | 919.9 | 79.55 | 0.712 | length | True |
| 2000-prose-2 | 2000 | 512 | 2219 | 0 | 2,270.2 | 59.24 | 0.548 | length | True |
| 2000-code-2 | 2000 | 512 | 2016 | 0 | 2,358.8 | 74.23 | 0.665 | length | True |
| 8000-prose-2 | 8000 | 512 | 2251 | 0 | 2,568.8 | 53.10 | 0.502 | length | True |
| 8000-code-2 | 8000 | 512 | 2013 | 0 | 2,582.4 | 72.68 | 0.675 | length | True |
| 32000-prose-2 | 32000 | 512 | 740 | 1604 | 2,369.0 | 50.05 | 0.539 | length | True |
| 32000-code-2 | 32000 | 512 | 1965 | 0 | 2,370.0 | 59.01 | 0.603 | length | True |
| 48000-prose-2 | 48000 | 512 | 2361 | 0 | 2,175.4 | 51.46 | 0.591 | length | True |
| 48000-code-2 | 48000 | 512 | 2053 | 0 | 2,253.3 | 64.04 | 0.733 | length | True |
| 48896-prose-2 | 48896 | 512 | 2205 | 0 | 2,197.1 | 43.13 | 0.482 | length | True |
| 48896-code-2 | 48896 | 512 | 2068 | 0 | 2,220.3 | 55.93 | 0.676 | length | True |
| 49152-prose-2 | 49152 | 512 | 2168 | 0 | 2,172.3 | 43.67 | 0.573 | length | True |
| 49152-code-2 | 49152 | 512 | 1969 | 0 | 2,215.0 | 53.56 | 0.698 | length | True |
| 50000-prose-2 | 50000 | 512 | 2377 | 0 | 2,205.4 | 49.56 | 0.649 | length | True |
| 50000-code-2 | 50000 | 512 | 1969 | 0 | 2,193.0 | 55.43 | 0.725 | length | True |
| 64000-prose-2 | 64000 | 512 | 2161 | 0 | 2,086.3 | 42.69 | 0.571 | length | True |
| 64000-code-2 | 64000 | 512 | 2249 | 0 | 2,068.0 | 49.86 | 0.690 | length | True |
| 256-prose-3 | 256 | 512 | 2091 | 0 | 871.4 | 58.30 | 0.509 | length | True |
| 256-code-3 | 256 | 512 | 2280 | 0 | 935.0 | 75.75 | 0.714 | length | True |
| 2000-prose-3 | 2000 | 512 | 2214 | 0 | 2,376.0 | 64.69 | 0.642 | length | True |
| 2000-code-3 | 2000 | 512 | 2243 | 0 | 2,361.5 | 75.97 | 0.677 | length | True |
| 8000-prose-3 | 8000 | 512 | 2190 | 0 | 2,604.5 | 60.60 | 0.603 | length | True |
| 8000-code-3 | 8000 | 512 | 1972 | 0 | 2,590.0 | 73.95 | 0.704 | length | True |
| 32000-prose-3 | 32000 | 512 | 2199 | 0 | 2,393.8 | 53.51 | 0.596 | length | True |
| 32000-code-3 | 32000 | 512 | 1966 | 0 | 2,373.7 | 66.99 | 0.685 | length | True |
| 48000-prose-3 | 48000 | 512 | 2416 | 0 | 2,184.9 | 51.58 | 0.587 | length | True |
| 48000-code-3 | 48000 | 512 | 2124 | 0 | 2,217.7 | 63.13 | 0.689 | length | True |
| 48896-prose-3 | 48896 | 512 | 2248 | 0 | 2,195.1 | 42.31 | 0.496 | length | True |
| 48896-code-3 | 48896 | 512 | 2016 | 0 | 2,189.2 | 56.63 | 0.659 | length | True |
| 49152-prose-3 | 49152 | 512 | 2337 | 0 | 2,206.4 | 43.02 | 0.548 | length | True |
| 49152-code-3 | 49152 | 512 | 2147 | 0 | 2,198.8 | 49.57 | 0.619 | length | True |
| 50000-prose-3 | 50000 | 512 | 2171 | 0 | 2,203.5 | 43.33 | 0.557 | length | True |
| 50000-code-3 | 50000 | 512 | 2096 | 0 | 2,216.1 | 51.49 | 0.638 | length | True |
| 64000-prose-3 | 64000 | 512 | 2267 | 0 | 2,051.3 | 48.60 | 0.644 | length | True |
| 64000-code-3 | 64000 | 512 | 2011 | 0 | 2,096.5 | 48.18 | 0.632 | length | True |
| 128000-prose-1 | 128000 | 512 | 2264 | 0 | 1,655.8 | 35.03 | 0.600 | length | True |
| 128000-code-1 | 128000 | 512 | 2146 | 0 | 1,664.4 | 41.10 | 0.707 | length | True |
| 198976-prose-1 | 198976 | 512 | 2156 | 0 | 1,345.5 | 24.55 | 0.480 | length | True |
| 198976-code-1 | 198976 | 512 | 1861 | 0 | 1,284.2 | 35.29 | 0.721 | length | True |

### undrafted

| Case | Input | Output | Reasoning chars | Visible chars | Prefill | Decode | Acceptance | Finish | Valid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 256-prose-1 | 256 | 512 | 2350 | 0 | 996.6 | 49.19 | — | length | True |
| 256-code-1 | 255 | 512 | 2198 | 0 | 994.9 | 49.24 | — | length | True |
| 2000-prose-1 | 2000 | 512 | 2275 | 0 | 2,462.4 | 47.35 | — | length | True |
| 2000-code-1 | 2000 | 512 | 2185 | 0 | 2,452.3 | 47.40 | — | length | True |
| 8000-prose-1 | 8000 | 512 | 2126 | 0 | 2,692.6 | 45.59 | — | length | True |
| 8000-code-1 | 8000 | 512 | 2061 | 0 | 2,711.7 | 45.62 | — | length | True |
| 32000-prose-1 | 32000 | 512 | 2154 | 0 | 2,478.3 | 39.14 | — | length | True |
| 32000-code-1 | 32000 | 512 | 2205 | 0 | 2,452.6 | 39.18 | — | length | True |
| 48000-prose-1 | 48000 | 512 | 2372 | 0 | 2,302.7 | 35.93 | — | length | True |
| 48000-code-1 | 48000 | 512 | 1911 | 0 | 2,296.0 | 35.96 | — | length | True |
| 48896-prose-1 | 48896 | 512 | 1998 | 0 | 2,276.1 | 35.85 | — | length | True |
| 48896-code-1 | 48896 | 512 | 2136 | 0 | 2,270.6 | 35.91 | — | length | True |
| 49152-prose-1 | 49152 | 512 | 1668 | 433 | 2,250.9 | 35.75 | — | length | True |
| 49152-code-1 | 49152 | 512 | 2179 | 0 | 2,252.4 | 35.70 | — | length | True |
| 50000-prose-1 | 50000 | 512 | 2204 | 0 | 2,248.3 | 35.59 | — | length | True |
| 50000-code-1 | 50000 | 512 | 2148 | 0 | 2,263.0 | 35.61 | — | length | True |
| 64000-prose-1 | 64000 | 512 | 2290 | 0 | 2,153.8 | 33.29 | — | length | True |
| 64000-code-1 | 64000 | 512 | 2040 | 0 | 2,142.4 | 33.30 | — | length | True |
| 256-prose-2 | 256 | 512 | 2140 | 0 | 999.3 | 49.18 | — | length | True |
| 256-code-2 | 255 | 512 | 2437 | 0 | 979.6 | 49.30 | — | length | True |
| 2000-prose-2 | 2000 | 512 | 2210 | 0 | 2,452.2 | 47.47 | — | length | True |
| 2000-code-2 | 2000 | 512 | 2108 | 0 | 2,466.2 | 47.52 | — | length | True |
| 256-prose-3 | 256 | 512 | 2218 | 0 | 993.6 | 49.14 | — | length | True |
| 256-code-3 | 256 | 512 | 2246 | 0 | 1,006.0 | 49.23 | — | length | True |
| 2000-prose-3 | 2000 | 512 | 2376 | 0 | 2,483.9 | 47.46 | — | length | True |
| 2000-code-3 | 2000 | 512 | 2049 | 0 | 2,487.5 | 47.52 | — | length | True |
| 128000-prose-1 | 128000 | 512 | 2315 | 0 | 1,740.3 | 24.86 | — | length | True |
| 128000-code-1 | 128000 | 512 | 2140 | 0 | 1,703.9 | 24.94 | — | length | True |
| 198976-prose-1 | 198976 | 512 | 2287 | 0 | 1,304.8 | 20.73 | — | length | True |
| 198976-code-1 | 198976 | 512 | 1869 | 0 | 1,315.9 | 20.73 | — | length | True |

## Validation, limits and raw evidence

Measurement-protocol validation: **True**. {"complete": true, "expected_per_configuration": {"current": 58, "undrafted": 30}, "actual_counts": {"current": 58, "undrafted": 30}, "sampler_overrides": 0, "pi_requests": 15, "pi_sampler_overrides": 0, "pi_budgets_valid": true, "passed": true, "undrafted_proposals_zero": true, "speculative_repeatability_passed": true, "exact_seeded_equivalence_passed": true, "case_sets_match": true, "standard_valid": true, "c4_valid": true}. This is separate from functional grades, exact speculative equivalence, and report conclusions.

Long endpoint measurements have one trial per task/configuration; three-trial measurements also retain sampling and thermal noise. Acceptance varies with generated content. These local measurements are not a reproduction of another machine’s published card. No power or kernel tuning was performed.

- [results/inkling-91ce55f0-20261202/README.md](results/inkling-91ce55f0-20261202/README.md)

- [results/inkling-91ce55f0-20261202/agent-off.json](results/inkling-91ce55f0-20261202/agent-off.json)

- [results/inkling-91ce55f0-20261202/agent-off.log](results/inkling-91ce55f0-20261202/agent-off.log)

- [results/inkling-91ce55f0-20261202/agent-on.json](results/inkling-91ce55f0-20261202/agent-on.json)

- [results/inkling-91ce55f0-20261202/agent-on.log](results/inkling-91ce55f0-20261202/agent-on.log)

- [results/inkling-91ce55f0-20261202/asset-identity.json](results/inkling-91ce55f0-20261202/asset-identity.json)

- [results/inkling-91ce55f0-20261202/branch-verification.json](results/inkling-91ce55f0-20261202/branch-verification.json)

- [results/inkling-91ce55f0-20261202/c4-1.log](results/inkling-91ce55f0-20261202/c4-1.log)

- [results/inkling-91ce55f0-20261202/c4-2.log](results/inkling-91ce55f0-20261202/c4-2.log)

- [results/inkling-91ce55f0-20261202/c4-3.log](results/inkling-91ce55f0-20261202/c4-3.log)

- [results/inkling-91ce55f0-20261202/c4-undrafted-1.log](results/inkling-91ce55f0-20261202/c4-undrafted-1.log)

- [results/inkling-91ce55f0-20261202/c4-undrafted-2.log](results/inkling-91ce55f0-20261202/c4-undrafted-2.log)

- [results/inkling-91ce55f0-20261202/c4-undrafted-3.log](results/inkling-91ce55f0-20261202/c4-undrafted-3.log)

- [results/inkling-91ce55f0-20261202/commits.json](results/inkling-91ce55f0-20261202/commits.json)

- [results/inkling-91ce55f0-20261202/complete](results/inkling-91ce55f0-20261202/complete)

- [results/inkling-91ce55f0-20261202/current](results/inkling-91ce55f0-20261202/current)

- [results/inkling-91ce55f0-20261202/fetch.log](results/inkling-91ce55f0-20261202/fetch.log)

- [results/inkling-91ce55f0-20261202/git-head.txt](results/inkling-91ce55f0-20261202/git-head.txt)

- [results/inkling-91ce55f0-20261202/hardware-telemetry.jsonl](results/inkling-91ce55f0-20261202/hardware-telemetry.jsonl)

- [results/inkling-91ce55f0-20261202/hardware.json](results/inkling-91ce55f0-20261202/hardware.json)

- [results/inkling-91ce55f0-20261202/hf-head-final.json](results/inkling-91ce55f0-20261202/hf-head-final.json)

- [results/inkling-91ce55f0-20261202/hf-head.json](results/inkling-91ce55f0-20261202/hf-head.json)

- [results/inkling-91ce55f0-20261202/installed-sdk-metadata.json](results/inkling-91ce55f0-20261202/installed-sdk-metadata.json)

- [results/inkling-91ce55f0-20261202/llm_config.json](results/inkling-91ce55f0-20261202/llm_config.json)

- [results/inkling-91ce55f0-20261202/max-decode](results/inkling-91ce55f0-20261202/max-decode)

- [results/inkling-91ce55f0-20261202/max-decode-low-effort](results/inkling-91ce55f0-20261202/max-decode-low-effort)

- [results/inkling-91ce55f0-20261202/max-decode-low-effort.log](results/inkling-91ce55f0-20261202/max-decode-low-effort.log)

- [results/inkling-91ce55f0-20261202/max-decode.log](results/inkling-91ce55f0-20261202/max-decode.log)

- [results/inkling-91ce55f0-20261202/model.json](results/inkling-91ce55f0-20261202/model.json)

- [results/inkling-91ce55f0-20261202/model.json.lock](results/inkling-91ce55f0-20261202/model.json.lock)

- [results/inkling-91ce55f0-20261202/package-diff.json](results/inkling-91ce55f0-20261202/package-diff.json)

- [results/inkling-91ce55f0-20261202/perf-long-1.log](results/inkling-91ce55f0-20261202/perf-long-1.log)

- [results/inkling-91ce55f0-20261202/perf-long-2.log](results/inkling-91ce55f0-20261202/perf-long-2.log)

- [results/inkling-91ce55f0-20261202/perf-long-3.log](results/inkling-91ce55f0-20261202/perf-long-3.log)

- [results/inkling-91ce55f0-20261202/perf-short-1.log](results/inkling-91ce55f0-20261202/perf-short-1.log)

- [results/inkling-91ce55f0-20261202/perf-short-2.log](results/inkling-91ce55f0-20261202/perf-short-2.log)

- [results/inkling-91ce55f0-20261202/perf-short-3.log](results/inkling-91ce55f0-20261202/perf-short-3.log)

- [results/inkling-91ce55f0-20261202/perf.jsonl](results/inkling-91ce55f0-20261202/perf.jsonl)

- [results/inkling-91ce55f0-20261202/pi-prepare.log](results/inkling-91ce55f0-20261202/pi-prepare.log)

- [results/inkling-91ce55f0-20261202/pi-version.txt](results/inkling-91ce55f0-20261202/pi-version.txt)

- [results/inkling-91ce55f0-20261202/pi.log](results/inkling-91ce55f0-20261202/pi.log)

- [results/inkling-91ce55f0-20261202/prepare.log](results/inkling-91ce55f0-20261202/prepare.log)

- [results/inkling-91ce55f0-20261202/prose-code-1.log](results/inkling-91ce55f0-20261202/prose-code-1.log)

- [results/inkling-91ce55f0-20261202/prose-code-2.log](results/inkling-91ce55f0-20261202/prose-code-2.log)

- [results/inkling-91ce55f0-20261202/prose-code-3.log](results/inkling-91ce55f0-20261202/prose-code-3.log)

- [results/inkling-91ce55f0-20261202/prose-code-large.log](results/inkling-91ce55f0-20261202/prose-code-large.log)

- [results/inkling-91ce55f0-20261202/prose-code-manifest.json](results/inkling-91ce55f0-20261202/prose-code-manifest.json)

- [results/inkling-91ce55f0-20261202/realistic-short](results/inkling-91ce55f0-20261202/realistic-short)

- [results/inkling-91ce55f0-20261202/realistic-short.log](results/inkling-91ce55f0-20261202/realistic-short.log)

- [results/inkling-91ce55f0-20261202/requests](results/inkling-91ce55f0-20261202/requests)

- [results/inkling-91ce55f0-20261202/reuse-off.log](results/inkling-91ce55f0-20261202/reuse-off.log)

- [results/inkling-91ce55f0-20261202/reuse-on.log](results/inkling-91ce55f0-20261202/reuse-on.log)

- [results/inkling-91ce55f0-20261202/run.log](results/inkling-91ce55f0-20261202/run.log)

- [results/inkling-91ce55f0-20261202/sampling-audit.jsonl](results/inkling-91ce55f0-20261202/sampling-audit.jsonl)

- [results/inkling-91ce55f0-20261202/sdk.json](results/inkling-91ce55f0-20261202/sdk.json)

- [results/inkling-91ce55f0-20261202/server-depth3.log](results/inkling-91ce55f0-20261202/server-depth3.log)

- [results/inkling-91ce55f0-20261202/server-drafted.log](results/inkling-91ce55f0-20261202/server-drafted.log)

- [results/inkling-91ce55f0-20261202/server-undrafted.log](results/inkling-91ce55f0-20261202/server-undrafted.log)

- [results/inkling-91ce55f0-20261202/spec-depth3.log](results/inkling-91ce55f0-20261202/spec-depth3.log)

- [results/inkling-91ce55f0-20261202/spec-off.log](results/inkling-91ce55f0-20261202/spec-off.log)

- [results/inkling-91ce55f0-20261202/spec-on.log](results/inkling-91ce55f0-20261202/spec-on.log)

- [results/inkling-91ce55f0-20261202/speculation](results/inkling-91ce55f0-20261202/speculation)

- [results/inkling-91ce55f0-20261202/start-depth3.log](results/inkling-91ce55f0-20261202/start-depth3.log)

- [results/inkling-91ce55f0-20261202/start-undrafted.log](results/inkling-91ce55f0-20261202/start-undrafted.log)

- [results/inkling-91ce55f0-20261202/start.log](results/inkling-91ce55f0-20261202/start.log)

- [results/inkling-91ce55f0-20261202/state](results/inkling-91ce55f0-20261202/state)

- [results/inkling-91ce55f0-20261202/status.json](results/inkling-91ce55f0-20261202/status.json)

- [results/inkling-91ce55f0-20261202/summary.json](results/inkling-91ce55f0-20261202/summary.json)

- [results/inkling-91ce55f0-20261202/telemetry-stop](results/inkling-91ce55f0-20261202/telemetry-stop)

- [results/inkling-91ce55f0-20261202/test-scope.json](results/inkling-91ce55f0-20261202/test-scope.json)

- [results/inkling-91ce55f0-20261202/undrafted](results/inkling-91ce55f0-20261202/undrafted)

- [results/inkling-91ce55f0-20261202/undrafted-1.log](results/inkling-91ce55f0-20261202/undrafted-1.log)

- [results/inkling-91ce55f0-20261202/undrafted-2.log](results/inkling-91ce55f0-20261202/undrafted-2.log)

- [results/inkling-91ce55f0-20261202/undrafted-3.log](results/inkling-91ce55f0-20261202/undrafted-3.log)

- [results/inkling-91ce55f0-20261202/undrafted-large.log](results/inkling-91ce55f0-20261202/undrafted-large.log)

- [results/inkling-91ce55f0-20261202/validation.json](results/inkling-91ce55f0-20261202/validation.json)

- [results/pi-inkling-91ce55f0-20261202/32000/result.json](results/pi-inkling-91ce55f0-20261202/32000/result.json)

- [results/pi-inkling-91ce55f0-20261202/32000/session.html](results/pi-inkling-91ce55f0-20261202/32000/session.html)

- [results/pi-inkling-91ce55f0-20261202/32000/provider-requests.jsonl](results/pi-inkling-91ce55f0-20261202/32000/provider-requests.jsonl)

- [results/pi-inkling-91ce55f0-20261202/32000/request-limits.jsonl](results/pi-inkling-91ce55f0-20261202/32000/request-limits.jsonl)

- [results/pi-inkling-91ce55f0-20261202/32000/phase-1-patch.diff](results/pi-inkling-91ce55f0-20261202/32000/phase-1-patch.diff)

- [results/pi-inkling-91ce55f0-20261202/32000/phase-2-patch.diff](results/pi-inkling-91ce55f0-20261202/32000/phase-2-patch.diff)

- [results/pi-inkling-91ce55f0-20261202/manifest.json](results/pi-inkling-91ce55f0-20261202/manifest.json)

- [models/inkling-91ce55f0-200k/model.json](models/inkling-91ce55f0-200k/model.json)

- [results/inkling-c7f373c1-20261201/perf.jsonl](results/inkling-c7f373c1-20261201/perf.jsonl)

- [results/inkling-c7f373c1-20261201/current/results.json](results/inkling-c7f373c1-20261201/current/results.json)

- [scripts/run-inkling-dec2.sh](source-snapshot/scripts/run-inkling-dec2.sh)

- [scripts/inkling-dec2-spec.py](source-snapshot/scripts/inkling-dec2-spec.py)

Regenerate without inference: `runtime/.tools/bin/python scripts/report-inkling-dec2.py`.
