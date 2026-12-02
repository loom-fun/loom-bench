# Change request 02: batch audit CLI

Implement `python3 -m delivery.cli --policies DIR --now-ms INTEGER [--summary PATH]` as a JSONL filter. Reuse the repaired config loader, engine, and one ReceiptStore for the whole invocation. Preserve input ordering and cross-tenant isolation. Do not modify tests, policies, fixtures, or documentation.

Every nonblank input line is a JSON event. For a valid event, emit the engine result plus `line` (physical 1-based input line number) and `owner` (effective policy.audit.owner). Blank lines emit nothing but still advance physical line numbers. Invalid JSON, a non-object record, a missing required field, an unknown tenant, or an exception from validation emits exactly `{ "action": "invalid", "line": N, "reason": "invalid_record" }`. Continue processing and exit zero even if some records are invalid. Do not leak exception details or arbitrary record fields into output. Required event fields: tenant, id, status, method, attempt.

If --summary is supplied, write JSON with `actions` containing counts for ack, retry, dead_letter, duplicate, invalid (all five keys even when zero), and `tenants` mapping each valid tenant to its own five-key action counts. Invalid records only increment the global invalid count. Use UTC epoch milliseconds consistently. The same event ID can occur in different tenants. Only successful acknowledgments create receipts. A second failed attempt scheduled for retry remains independently processable.

Use stdlib argparse/json. Do not install dependencies or make network calls. Verify with `python3 -m unittest discover -s tests -v` and a CLI smoke test against fixtures/events.jsonl. A nonempty stream must produce no banners, logging, or other non-JSON stdout.
