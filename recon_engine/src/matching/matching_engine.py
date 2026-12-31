"""
Matching engine.

Reconciliation matches two sides:
  SIDE A = bank-reported transactions (MT940 / CAMT.053 / bank CSV)
  SIDE B = internal ledger (system of record)

Matching runs in ordered stages, each stricter-to-looser, stopping at the
first stage that yields a match for a given record (a record matched at
Stage 1 is never re-evaluated at Stage 2). This mirrors standard
reconciliation-platform design: cheap deterministic keys first, fuzzy/
tolerant logic only for what survives, exceptions only for what's left.

  Stage 1 - EXACT:      (bank_code, rail, txn_ref, amount, dc_indicator) exact
  Stage 2 - REF_TOL:     same txn_ref + rail, amount within tolerance (fees/FX
                         rounding), value_date within +/- N days
  Stage 3 - FUZZY:       no reliable common reference (common for legacy CSV
                         feeds); match on (bank_code, rail, amount exact,
                         dc_indicator, date within window) with at most one
                         candidate — ambiguous many-to-many candidates are
                         NOT auto-matched, they fall through to exceptions
                         for human review (avoids false positives)
  Stage 4 - UNMATCHED:   everything left becomes an exception record

Design principle: never guess when ambiguous. A false "match" is worse
than an exception, since it silently hides a real settlement break.
"""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import List, Dict, Optional
from collections import defaultdict

from src.normalization.schema import NormalizedTransaction


@dataclass
class MatchResult:
    stage: str
    bank_txn: Optional[NormalizedTransaction]
    ledger_txn: Optional[NormalizedTransaction]
    confidence: float
    notes: str = ""


class MatchingEngine:
    def __init__(self, amount_tolerance: Decimal = Decimal("1.00"), date_window_days: int = 2):
        self.amount_tolerance = amount_tolerance
        self.date_window_days = date_window_days

    def run(
        self,
        bank_txns: List[NormalizedTransaction],
        ledger_txns: List[NormalizedTransaction],
    ) -> Dict[str, List]:
        unmatched_bank = list(bank_txns)
        unmatched_ledger = list(ledger_txns)
        matches: List[MatchResult] = []

        unmatched_bank, unmatched_ledger, m1 = self._stage1_exact(unmatched_bank, unmatched_ledger)
        matches += m1

        unmatched_bank, unmatched_ledger, m2 = self._stage2_ref_tolerant(unmatched_bank, unmatched_ledger)
        matches += m2

        unmatched_bank, unmatched_ledger, m3 = self._stage3_fuzzy(unmatched_bank, unmatched_ledger)
        matches += m3

        return {
            "matched": matches,
            "unmatched_bank": unmatched_bank,      # e.g. bank shows it, ledger doesn't -> possible unposted/missing entry
            "unmatched_ledger": unmatched_ledger,  # e.g. ledger shows it, bank doesn't -> possible failed/unsettled txn
        }

    # ---- Stage 1: exact key match -------------------------------------
    def _stage1_exact(self, bank_txns, ledger_txns):
        def key(t: NormalizedTransaction):
            return (t.bank_code, t.rail, t.txn_ref, t.amount, t.dc_indicator)

        ledger_index: Dict[tuple, List[NormalizedTransaction]] = defaultdict(list)
        for l in ledger_txns:
            ledger_index[key(l)].append(l)

        matched: List[MatchResult] = []
        remaining_bank = []
        used_ledger_ids = set()

        for b in bank_txns:
            candidates = ledger_index.get(key(b), [])
            candidates = [c for c in candidates if c.record_hash not in used_ledger_ids]
            if candidates:
                chosen = candidates[0]
                used_ledger_ids.add(chosen.record_hash)
                matched.append(MatchResult("EXACT", b, chosen, 1.0, "Exact key match"))
            else:
                remaining_bank.append(b)

        remaining_ledger = [l for l in ledger_txns if l.record_hash not in used_ledger_ids]
        return remaining_bank, remaining_ledger, matched

    # ---- Stage 2: same reference, tolerant amount/date -----------------
    def _stage2_ref_tolerant(self, bank_txns, ledger_txns):
        ledger_by_ref: Dict[tuple, List[NormalizedTransaction]] = defaultdict(list)
        for l in ledger_txns:
            ledger_by_ref[(l.bank_code, l.rail, l.txn_ref)].append(l)

        matched: List[MatchResult] = []
        remaining_bank = []
        used_ledger_ids = set()

        for b in bank_txns:
            candidates = [
                c for c in ledger_by_ref.get((b.bank_code, b.rail, b.txn_ref), [])
                if c.record_hash not in used_ledger_ids
            ]
            best = None
            for c in candidates:
                amt_diff = abs(c.amount - b.amount)
                date_diff = abs((c.value_date - b.value_date).days)
                if amt_diff <= self.amount_tolerance and date_diff <= self.date_window_days:
                    best = c
                    break
            if best is not None:
                used_ledger_ids.add(best.record_hash)
                notes = f"Ref match, amount diff={abs(best.amount-b.amount)}, date diff={abs((best.value_date-b.value_date).days)}d"
                matched.append(MatchResult("REF_TOLERANT", b, best, 0.9, notes))
            else:
                remaining_bank.append(b)

        remaining_ledger = [l for l in ledger_txns if l.record_hash not in used_ledger_ids]
        return remaining_bank, remaining_ledger, matched

    # ---- Stage 3: fuzzy match on amount+date, single-candidate only ----
    def _stage3_fuzzy(self, bank_txns, ledger_txns):
        matched: List[MatchResult] = []
        remaining_bank = []
        used_ledger_ids = set()

        for b in bank_txns:
            candidates = [
                l for l in ledger_txns
                if l.record_hash not in used_ledger_ids
                and l.bank_code == b.bank_code
                and l.rail == b.rail
                and l.dc_indicator == b.dc_indicator
                and l.amount == b.amount
                and abs((l.value_date - b.value_date).days) <= self.date_window_days
            ]
            if len(candidates) == 1:
                chosen = candidates[0]
                used_ledger_ids.add(chosen.record_hash)
                matched.append(MatchResult(
                    "FUZZY", b, chosen, 0.7,
                    "Single unambiguous candidate on amount+date+rail (no common reference)"
                ))
            else:
                remaining_bank.append(b)
                if len(candidates) > 1:
                    pass  # ambiguous -> deliberately left unmatched, becomes exception

        remaining_ledger = [l for l in ledger_txns if l.record_hash not in used_ledger_ids]
        return remaining_bank, remaining_ledger, matched
