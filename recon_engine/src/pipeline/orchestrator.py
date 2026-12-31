"""
Pipeline orchestrator.

Wires the four stages together end-to-end:

  INGEST -> NORMALIZE -> DEDUPE -> MATCH -> CLASSIFY EXCEPTIONS -> REPORT

Design notes for scale / production alignment:
- Each source file is ingested independently and tagged with an
  ingestion_batch_id, so a single bad file can be re-run/replayed without
  reprocessing the whole batch (idempotent re-ingestion via record_hash
  dedup below).
- Parsing and matching are pure functions over in-memory lists here for
  clarity; in a production/high-volume deployment the same functions plug
  into a distributed pipeline (e.g. Spark/Flink for parse+normalize,
  a keyed shuffle on (bank_code, rail, txn_ref) for match stage 1/2, and
  a message queue such as Kafka feeding the exception queue) without
  changing the core algorithms - the logic here is deliberately kept
  side-effect-free so it parallelizes.
- Logging is structured (one line per stage per file) to support
  observability/alerting in a real deployment.
"""

import logging
import sys
import uuid
from datetime import date
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.normalization.schema import NormalizedTransaction
from src.parsers.mt940_parser import parse_mt940
from src.parsers.camt053_parser import parse_camt053
from src.parsers.csv_parser import parse_bank_csv
from src.parsers.ledger_parser import parse_internal_ledger
from src.matching.matching_engine import MatchingEngine
from src.exceptions.exception_handler import classify_exceptions

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("recon.pipeline")


class IngestionError(Exception):
    """Raised when a source file fails to parse; carries the file for the failed-ingestion report."""
    def __init__(self, file_path: str, source_format: str, original: Exception):
        self.file_path = file_path
        self.source_format = source_format
        self.original = original
        super().__init__(f"Failed to ingest {file_path} ({source_format}): {original}")


def _dedupe(txns: List[NormalizedTransaction]) -> List[NormalizedTransaction]:
    """Idempotent re-ingestion guard: drop records with a repeated record_hash."""
    seen = set()
    out = []
    for t in txns:
        if t.record_hash in seen:
            continue
        seen.add(t.record_hash)
        out.append(t)
    return out


class ReconciliationPipeline:
    def __init__(self, amount_tolerance="1.00", date_window_days=2):
        from decimal import Decimal
        self.engine = MatchingEngine(Decimal(amount_tolerance), date_window_days)
        self.batch_id = str(uuid.uuid4())[:8]
        self.failed_ingestions: List[IngestionError] = []

    def ingest(self, sources: List[dict]) -> List[NormalizedTransaction]:
        """
        sources: list of {"type": "mt940"|"camt053"|"csv", "path": str, "bank_code": str}
        """
        all_txns: List[NormalizedTransaction] = []
        for src in sources:
            try:
                if src["type"] == "mt940":
                    txns = parse_mt940(src["path"], src["bank_code"])
                elif src["type"] == "camt053":
                    txns = parse_camt053(src["path"], src["bank_code"])
                elif src["type"] == "csv":
                    txns = parse_bank_csv(src["path"], src["bank_code"])
                else:
                    raise ValueError(f"Unknown source type: {src['type']}")
                for t in txns:
                    t.ingestion_batch_id = self.batch_id
                logger.info("Ingested %d records from %s [%s/%s]",
                            len(txns), src["path"], src["bank_code"], src["type"])
                all_txns.extend(txns)
            except Exception as e:
                err = IngestionError(src["path"], src["type"], e)
                logger.error(str(err))
                self.failed_ingestions.append(err)
        return all_txns

    def run(self, bank_sources: List[dict], ledger_path: str, as_of: date = None) -> dict:
        as_of = as_of or date.today()

        logger.info("=== STAGE: INGEST + NORMALIZE (bank side) ===")
        bank_txns_raw = self.ingest(bank_sources)
        bank_txns = _dedupe(bank_txns_raw)
        logger.info("Bank side: %d raw -> %d after dedup", len(bank_txns_raw), len(bank_txns))

        logger.info("=== STAGE: INGEST + NORMALIZE (ledger side) ===")
        ledger_txns_raw = parse_internal_ledger(ledger_path)
        ledger_txns = _dedupe(ledger_txns_raw)
        logger.info("Ledger side: %d raw -> %d after dedup", len(ledger_txns_raw), len(ledger_txns))

        logger.info("=== STAGE: MATCH ===")
        match_output = self.engine.run(bank_txns, ledger_txns)
        logger.info(
            "Matched: %d (EXACT=%d, REF_TOLERANT=%d, FUZZY=%d) | Unmatched bank=%d | Unmatched ledger=%d",
            len(match_output["matched"]),
            sum(1 for m in match_output["matched"] if m.stage == "EXACT"),
            sum(1 for m in match_output["matched"] if m.stage == "REF_TOLERANT"),
            sum(1 for m in match_output["matched"] if m.stage == "FUZZY"),
            len(match_output["unmatched_bank"]),
            len(match_output["unmatched_ledger"]),
        )

        logger.info("=== STAGE: EXCEPTION CLASSIFICATION ===")
        exceptions = classify_exceptions(
            match_output["unmatched_bank"], match_output["unmatched_ledger"], as_of
        )
        logger.info("Generated %d exception cases", len(exceptions))

        total_txns = len(bank_txns) + len(ledger_txns)
        matched_txns = len(match_output["matched"]) * 2
        match_rate = (matched_txns / total_txns * 100) if total_txns else 0.0

        return {
            "batch_id": self.batch_id,
            "bank_txns": bank_txns,
            "ledger_txns": ledger_txns,
            "matches": match_output["matched"],
            "exceptions": exceptions,
            "failed_ingestions": self.failed_ingestions,
            "match_rate_pct": round(match_rate, 2),
        }
