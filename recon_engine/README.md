# Multi-Bank Settlement Reconciliation Engine

[![CI](https://github.com/OWNER/REPO/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)

*(Replace `OWNER/REPO` above with your actual GitHub path once pushed, e.g. `venkateshsanka/recon-engine`.)*

Automated reconciliation of bank-reported settlement data (MT940, ISO 20022
CAMT.053, bank-specific CSV) against an internal ledger, across UPI, NEFT,
RTGS, IMPS and card rails.

## Structure

```
recon_engine/
├── src/
│   ├── normalization/schema.py      # Canonical Normalized Transaction (CNT)
│   ├── parsers/
│   │   ├── mt940_parser.py          # SWIFT MT940 tag-block parser
│   │   ├── camt053_parser.py        # ISO 20022 CAMT.053 XML parser
│   │   ├── csv_parser.py            # Bank CSV, declarative column mapping
│   │   └── ledger_parser.py         # Internal system-of-record ledger
│   ├── matching/matching_engine.py  # 3-stage deterministic->fuzzy matcher
│   ├── exceptions/exception_handler.py  # Break classification & triage
│   └── pipeline/orchestrator.py     # Wires ingest->normalize->match->except
├── data/generate_sample_data.py     # Simulated multi-bank data generator
├── tests/test_pipeline.py           # Unit tests (matching + exceptions)
├── run_demo.py                      # End-to-end demo run
└── outputs/                         # Generated reports (CSV/JSON)
```

## Run

```bash
cd data && python3 generate_sample_data.py && cd ..
python3 run_demo.py
python3 -m pytest tests/ -v      # or: python3 tests/test_pipeline.py
```

Outputs land in `outputs/`: `matched_transactions.csv`, `exceptions_report.csv`,
`failed_ingestions.csv`, `reconciliation_summary.json`.

## Design summary

- **Ingestion** is per-source-format, defensive (bad files fail gracefully
  and are reported, not crash the run), and format-specific parsers all
  converge on one canonical schema (`NormalizedTransaction`).
- **Matching** runs in ordered stages (exact key -> reference+tolerance ->
  unambiguous fuzzy) so nothing is guessed: ambiguous fuzzy candidates are
  deliberately left unmatched rather than risking a false positive.
- **Exceptions** are classified (bank-only, ledger-only, amount mismatch,
  duplicate-suspect, stale) and prioritized (value + age based) into
  ops queues, not just dumped as a flat unmatched list.
- **Idempotency**: every record carries a stable `record_hash`; re-running
  the pipeline on the same files does not create duplicate records.

See `reports/Reconciliation_Engine_Design_Report.docx` for the full
architecture write-up, algorithm rationale, and industry best-practice
alignment.
