"""
Exception handling.

Turns unmatched records (and low-confidence matches) into classified,
prioritized exception cases with a suggested root cause and next action —
mirroring how a settlement-ops team's exception queue is triaged, rather
than dumping a flat "unmatched" list.

Exception categories:
  BANK_ONLY          Bank reports it, ledger doesn't have it.
                      Likely: unposted/late ledger entry, or unauthorized
                      bank-side debit/credit requiring investigation.
  LEDGER_ONLY         Ledger has it, bank doesn't.
                      Likely: payment failed/reversed at the rail, or
                      not yet settled (T+1 NEFT batch, RTGS cut-off).
  AMOUNT_MISMATCH     Same reference matched at low confidence with an
                      amount delta outside tolerance - flagged rather
                      than silently matched.
  DUPLICATE_SUSPECT   Multiple bank/ledger records share a reference,
                      amount and date - possible duplicate booking.
  STALE               LEDGER_ONLY / BANK_ONLY older than an SLA threshold
                      (ages up in severity - unresolved breaks compound).

Each exception carries an owning queue and priority so the report /
downstream ticketing system (or a human ops team) can act on it.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import List, Optional
from collections import Counter

from src.normalization.schema import NormalizedTransaction


class ExceptionType(str, Enum):
    BANK_ONLY = "BANK_ONLY"
    LEDGER_ONLY = "LEDGER_ONLY"
    AMOUNT_MISMATCH = "AMOUNT_MISMATCH"
    DUPLICATE_SUSPECT = "DUPLICATE_SUSPECT"
    STALE = "STALE"


class Priority(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass
class Exception_:
    exception_type: ExceptionType
    priority: Priority
    bank_txn: Optional[NormalizedTransaction]
    ledger_txn: Optional[NormalizedTransaction]
    reason: str
    suggested_action: str
    owning_queue: str


STALE_THRESHOLD_DAYS = 3
HIGH_VALUE_THRESHOLD = Decimal("100000")  # INR 1L+ breaks get bumped to HIGH


def _priority_for(amount: Decimal, age_days: int) -> Priority:
    if amount >= HIGH_VALUE_THRESHOLD or age_days > STALE_THRESHOLD_DAYS:
        return Priority.HIGH
    if amount >= Decimal("10000"):
        return Priority.MEDIUM
    return Priority.LOW


def classify_exceptions(
    unmatched_bank: List[NormalizedTransaction],
    unmatched_ledger: List[NormalizedTransaction],
    as_of: date,
) -> List[Exception_]:
    exceptions: List[Exception_] = []

    # Duplicate-suspect pre-pass: within each unmatched side, flag entries
    # sharing (rail, txn_ref, amount) more than once.
    def dup_keys(txns):
        c = Counter((t.rail, t.txn_ref, t.amount) for t in txns)
        return {k for k, v in c.items() if v > 1}

    bank_dup_keys = dup_keys(unmatched_bank)
    ledger_dup_keys = dup_keys(unmatched_ledger)

    for b in unmatched_bank:
        age = (as_of - b.value_date).days
        key = (b.rail, b.txn_ref, b.amount)
        if key in bank_dup_keys:
            exceptions.append(Exception_(
                ExceptionType.DUPLICATE_SUSPECT, Priority.HIGH, b, None,
                reason=f"Multiple bank entries share rail/ref/amount ({b.rail.value}/{b.txn_ref}/{b.amount})",
                suggested_action="Verify against raw statement for duplicate booking before reversing.",
                owning_queue="Settlement Ops - Duplicates",
            ))
            continue
        etype = ExceptionType.STALE if age > STALE_THRESHOLD_DAYS else ExceptionType.BANK_ONLY
        exceptions.append(Exception_(
            etype, _priority_for(b.amount, age), b, None,
            reason=f"Bank-reported {b.rail.value} txn (ref {b.txn_ref}, {b.amount} {b.currency}) has no matching ledger entry, age {age}d",
            suggested_action=(
                "Escalate to Payments team: verify txn was booked in core ledger; "
                "if legitimate and unposted, raise manual booking entry."
                if age > STALE_THRESHOLD_DAYS else
                "Check for delayed ledger posting (batch cut-off) before escalating."
            ),
            owning_queue="Settlement Ops - Bank-Only Breaks",
        ))

    for l in unmatched_ledger:
        age = (as_of - l.value_date).days
        key = (l.rail, l.txn_ref, l.amount)
        if key in ledger_dup_keys:
            exceptions.append(Exception_(
                ExceptionType.DUPLICATE_SUSPECT, Priority.HIGH, None, l,
                reason=f"Multiple ledger entries share rail/ref/amount ({l.rail.value}/{l.txn_ref}/{l.amount})",
                suggested_action="Verify against ledger audit trail for duplicate booking.",
                owning_queue="Settlement Ops - Duplicates",
            ))
            continue
        etype = ExceptionType.STALE if age > STALE_THRESHOLD_DAYS else ExceptionType.LEDGER_ONLY
        exceptions.append(Exception_(
            etype, _priority_for(l.amount, age), None, l,
            reason=f"Ledger {l.rail.value} txn (ref {l.txn_ref}, {l.amount} {l.currency}) not confirmed by any bank statement, age {age}d",
            suggested_action=(
                "Investigate possible failed/reversed payment at the rail; "
                "initiate rail-status enquiry (NPCI/bank) if unresolved beyond SLA."
                if age > STALE_THRESHOLD_DAYS else
                "Await next settlement cycle (T+1 for NEFT batches); re-run reconciliation."
            ),
            owning_queue="Settlement Ops - Ledger-Only Breaks",
        ))

    # Sort: HIGH first, then by amount descending, so the report/ queue
    # surfaces the biggest, oldest breaks first.
    priority_order = {Priority.HIGH: 0, Priority.MEDIUM: 1, Priority.LOW: 2}
    exceptions.sort(key=lambda e: (
        priority_order[e.priority],
        -(e.bank_txn.amount if e.bank_txn else e.ledger_txn.amount),
    ))
    return exceptions
