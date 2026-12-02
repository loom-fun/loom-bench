# Reading and reproducing the evidence

Upload the contents of this directory to a GitHub repository to browse the Markdown and CSV files, or attach the ZIP to a release. The export does not create a repository or publish anything.

`results.csv` has one row per request and points to its original relative source. `summary.csv` contains exact-context medians and sample counts. JSON retains validation, speculative counter deltas, the SDK identity, pinned deployment, quality grades and Pi outcomes. Raw streamed events and generated text remain in `results/` in the final archive. `SHA256SUMS` covers every packaged file except the checksum list itself.

The full report uses project-relative evidence links. The final archive preserves those paths; an interim tables-only export may not contain the linked raw evidence yet. Historical comparison details are identified by their saved revision and are not fresh inference.

The source snapshot is an audit trail of the runner and helpers, not a turnkey SDK installer. It retains the original project layout and paths; adjust the project root and install the recorded SDK/tools before rerunning. The HF model revision and verified parameter identities are in `environment.json`. Download weights with native `loom-fetch`; weights and runtime binaries are intentionally absent. Generated request JSON files allow exact prompt replay on a separately prepared server. Keep recommended sampling controls omitted for default tests; preserve explicit seeds/depth/effort only for the labeled diagnostics.

Only benchmark-generated Pi fixtures and traces are exported, not user agent configuration or credentials. No inference is rerun by the export script. Rebuild the package from the original project after tests finish:

```bash
runtime/.tools/bin/python scripts/export-inkling-dec2.py --archive
```
