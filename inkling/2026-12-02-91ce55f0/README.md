# Inkling-2-Mini dev benchmark export

**Status: FINAL — suite finished.** Pinned revision `91ce55f03d890a39896787e714807c0610d0d8fd`.

- [Full benchmark report](REPORT.md): prefill, TTFT, decode, context sweep, speculative controls, code/math search, concurrency and Pi tests.
- [Per-request CSV](results.csv) and [aggregate CSV](summary.csv).
- [Standard sessions](standard.csv), [four-stream concurrency](concurrency.csv), and [Pi stages](pi.csv).
- [Machine-readable results](results.json) and [environment / model identities](environment.json).
- [How to use this export](REPRODUCING.md).

Rates are tokens/second; TTFT is seconds. Recommended sampling is temperature 1.0, top-p 1.0, top-k 0, min-p 0. Headline tests use default high thinking and adaptive speculation. Low-effort and seeded/fixed-depth diagnostics are labeled separately. Native generated counts include reasoning. Mixed-context batches are excluded at the user’s request. Partial/truncated outputs are retained and do not imply correct completed code or math. This is a local Strix Halo benchmark, not a model-card reproduction or proof of absence of regressions.

No model weights, SDK executables, credentials or package caches are included. The final archive includes generated benchmark prompts, model responses, measurement logs, hardware metadata and a source snapshot. Results remain provisional until all sections finish. Exact speculative-equivalence outcomes are independent of measurement-protocol validation.
