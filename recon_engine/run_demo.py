"""
End-to-end demo run of the reconciliation engine against simulated
multi-bank data. Produces:
  outputs/matched_transactions.csv
  outputs/exceptions_report.csv
  outputs/reconciliation_summary.json
  outputs/failed_ingestions.csv
"""

import csv
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.pipeline.orchestrator import ReconciliationPipeline

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
OUT = BASE / "outputs"
OUT.mkdir(exist_ok=True)

bank_sources = [
    {"type": "mt940", "path": str(DATA / "mt940_hdfc_20260714.sta"), "bank_code": "HDFC"},
    {"type": "camt053", "path": str(DATA / "camt053_icici_20260714.xml"), "bank_code": "ICICI"},
    {"type": "csv", "path": str(DATA / "axis_bank_20260714.csv"), "bank_code": "AXIS"},
    {"type": "csv", "path": str(DATA / "kotak_bank_20260714.csv"), "bank_code": "KOTAK"},
    # Deliberately unregistered bank profile -> demonstrates graceful ingestion failure
    {"type": "csv", "path": str(DATA / "malformed_feed_20260714.csv"), "bank_code": "UNKNOWNBANK"},
]
ledger_path = str(DATA / "internal_ledger_20260714.csv")

pipeline = ReconciliationPipeline(amount_tolerance="100.00", date_window_days=2)
result = pipeline.run(bank_sources, ledger_path, as_of=date(2026, 7, 14))

# ---- matched_transactions.csv -----------------------------------------
with open(OUT / "matched_transactions.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["stage", "confidence", "bank_code", "rail", "bank_ref", "ledger_ref",
                "bank_amount", "ledger_amount", "value_date", "notes"])
    for m in result["matches"]:
        w.writerow([
            m.stage, m.confidence, m.bank_txn.bank_code, m.bank_txn.rail.value,
            m.bank_txn.txn_ref, m.ledger_txn.txn_ref, m.bank_txn.amount,
            m.ledger_txn.amount, m.bank_txn.value_date, m.notes,
        ])

# ---- exceptions_report.csv --------------------------------------------
with open(OUT / "exceptions_report.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["exception_type", "priority", "owning_queue", "bank_code", "rail",
                "ref", "amount", "value_date", "reason", "suggested_action"])
    for e in result["exceptions"]:
        side = e.bank_txn or e.ledger_txn
        w.writerow([
            e.exception_type.value, e.priority.value, e.owning_queue,
            side.bank_code, side.rail.value, side.txn_ref, side.amount,
            side.value_date, e.reason, e.suggested_action,
        ])

# ---- failed_ingestions.csv ---------------------------------------------
with open(OUT / "failed_ingestions.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file_path", "source_format", "error"])
    for fi in result["failed_ingestions"]:
        w.writerow([fi.file_path, fi.source_format, str(fi.original)])

# ---- reconciliation_summary.json ---------------------------------------
exception_counts = {}
for e in result["exceptions"]:
    exception_counts[e.exception_type.value] = exception_counts.get(e.exception_type.value, 0) + 1

stage_counts = {}
for m in result["matches"]:
    stage_counts[m.stage] = stage_counts.get(m.stage, 0) + 1

summary = {
    "batch_id": result["batch_id"],
    "run_date": "2026-07-14",
    "totals": {
        "bank_side_records": len(result["bank_txns"]),
        "ledger_side_records": len(result["ledger_txns"]),
        "matched_pairs": len(result["matches"]),
        "unmatched_exceptions": len(result["exceptions"]),
        "match_rate_pct": result["match_rate_pct"],
        "failed_ingestions": len(result["failed_ingestions"]),
    },
    "matches_by_stage": stage_counts,
    "exceptions_by_type": exception_counts,
}
with open(OUT / "reconciliation_summary.json", "w") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))
