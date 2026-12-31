"""
Canonical Normalized Transaction (CNT) schema.

Every source format (MT940, CAMT.053, bank CSV, internal ledger) is parsed
into this single common representation before matching runs. This is the
core design principle that lets the matching engine stay format-agnostic:
it never sees MT940 tags or CAMT XML paths, only CNT records.
"""

from dataclasses import dataclass, field, asdict
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional
import hashlib


class SourceFormat(str, Enum):
    MT940 = "MT940"
    CAMT053 = "CAMT.053"
    BANK_CSV = "BANK_CSV"
    INTERNAL_LEDGER = "INTERNAL_LEDGER"


class RailType(str, Enum):
    UPI = "UPI"
    NEFT = "NEFT"
    RTGS = "RTGS"
    CARD = "CARD"
    IMPS = "IMPS"
    OTHER = "OTHER"


class DebitCredit(str, Enum):
    DEBIT = "D"
    CREDIT = "C"


@dataclass
class NormalizedTransaction:
    """
    Canonical Normalized Transaction (CNT) record.

    Field design notes:
    - `txn_ref` is the counterparty/rail-level reference (e.g. UPI RRN,
      UTR for NEFT/RTGS, card auth code) used for deterministic matching.
    - `amount` is always stored as Decimal, minor-unit-safe, never float,
      to avoid floating point reconciliation errors.
    - `amount_signed` folds debit/credit into sign so net-settlement
      checks are a simple sum.
    - `record_hash` is a stable fingerprint used for idempotent re-ingestion
      (re-running a pipeline on the same file must not create duplicates).
    """

    source_format: SourceFormat
    source_file: str
    bank_code: str                 # e.g. HDFC, ICICI, SBI, NPCI
    account_number: str
    rail: RailType
    txn_ref: str                   # UTR / RRN / auth code / bank reference
    value_date: date
    booking_date: Optional[date]
    amount: Decimal
    currency: str
    dc_indicator: DebitCredit
    counterparty_account: Optional[str] = None
    counterparty_name: Optional[str] = None
    narrative: str = ""
    statement_line_id: Optional[str] = None   # source-native line/entry id
    ingestion_batch_id: Optional[str] = None
    record_hash: str = field(default="", init=False)

    def __post_init__(self):
        self.record_hash = self._compute_hash()

    @property
    def amount_signed(self) -> Decimal:
        return self.amount if self.dc_indicator == DebitCredit.CREDIT else -self.amount

    def _compute_hash(self) -> str:
        basis = "|".join([
            self.source_format.value, self.bank_code, self.account_number,
            self.txn_ref, str(self.value_date), str(self.amount),
            self.dc_indicator.value, self.narrative[:50],
        ])
        return hashlib.sha256(basis.encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["amount"] = str(self.amount)
        d["value_date"] = self.value_date.isoformat()
        d["booking_date"] = self.booking_date.isoformat() if self.booking_date else None
        d["source_format"] = self.source_format.value
        d["rail"] = self.rail.value
        d["dc_indicator"] = self.dc_indicator.value
        return d
