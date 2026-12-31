"""
Unit tests covering the core reconciliation logic. Run with:
    python -m pytest tests/ -v
(or, if pytest isn't available, this file also runs standalone via __main__)
"""

import sys
from pathlib import Path
from datetime import date
from decimal import Decimal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.normalization.schema import NormalizedTransaction, SourceFormat, RailType, DebitCredit
from src.matching.matching_engine import MatchingEngine
from src.exceptions.exception_handler import classify_exceptions, ExceptionType


def _txn(**kwargs):
    defaults = dict(
        source_format=SourceFormat.BANK_CSV, source_file="t.csv", bank_code="HDFC",
        account_number="ACC1", rail=RailType.UPI, txn_ref="REF1",
        value_date=date(2026, 7, 14), booking_date=date(2026, 7, 14),
        amount=Decimal("100.00"), currency="INR", dc_indicator=DebitCredit.CREDIT,
    )
    defaults.update(kwargs)
    return NormalizedTransaction(**defaults)


def test_exact_match():
    bank = [_txn(txn_ref="A1", amount=Decimal("500"))]
    ledger = [_txn(txn_ref="A1", amount=Decimal("500"))]
    result = MatchingEngine().run(bank, ledger)
    assert len(result["matched"]) == 1
    assert result["matched"][0].stage == "EXACT"
    assert not result["unmatched_bank"] and not result["unmatched_ledger"]


def test_ref_tolerant_within_tolerance():
    bank = [_txn(txn_ref="A2", amount=Decimal("1000.00"))]
    ledger = [_txn(txn_ref="A2", amount=Decimal("1000.50"))]
    result = MatchingEngine(amount_tolerance=Decimal("1.00")).run(bank, ledger)
    assert len(result["matched"]) == 1
    assert result["matched"][0].stage == "REF_TOLERANT"


def test_ref_outside_tolerance_becomes_exception():
    bank = [_txn(txn_ref="A3", amount=Decimal("1000.00"))]
    ledger = [_txn(txn_ref="A3", amount=Decimal("1500.00"))]
    result = MatchingEngine(amount_tolerance=Decimal("1.00")).run(bank, ledger)
    assert len(result["matched"]) == 0
    assert len(result["unmatched_bank"]) == 1
    assert len(result["unmatched_ledger"]) == 1


def test_fuzzy_single_candidate_matches():
    bank = [_txn(txn_ref="", amount=Decimal("777.00"), rail=RailType.NEFT)]
    ledger = [_txn(txn_ref="LEDGERONLYREF", amount=Decimal("777.00"), rail=RailType.NEFT)]
    result = MatchingEngine().run(bank, ledger)
    assert len(result["matched"]) == 1
    assert result["matched"][0].stage == "FUZZY"


def test_fuzzy_ambiguous_candidates_not_matched():
    bank = [_txn(txn_ref="", amount=Decimal("777.00"), rail=RailType.NEFT)]
    ledger = [
        _txn(txn_ref="L1", amount=Decimal("777.00"), rail=RailType.NEFT),
        _txn(txn_ref="L2", amount=Decimal("777.00"), rail=RailType.NEFT),
    ]
    result = MatchingEngine().run(bank, ledger)
    assert len(result["matched"]) == 0
    assert len(result["unmatched_bank"]) == 1
    assert len(result["unmatched_ledger"]) == 2


def test_exception_classification_bank_only_and_ledger_only():
    bank_only = [_txn(txn_ref="B1")]
    ledger_only = [_txn(txn_ref="L1")]
    exceptions = classify_exceptions(bank_only, ledger_only, as_of=date(2026, 7, 14))
    types = {e.exception_type for e in exceptions}
    assert ExceptionType.BANK_ONLY in types
    assert ExceptionType.LEDGER_ONLY in types


def test_duplicate_suspect_detection():
    dup_bank = [
        _txn(txn_ref="DUP1", amount=Decimal("500")),
        _txn(txn_ref="DUP1", amount=Decimal("500")),
    ]
    exceptions = classify_exceptions(dup_bank, [], as_of=date(2026, 7, 14))
    assert all(e.exception_type == ExceptionType.DUPLICATE_SUSPECT for e in exceptions)


def test_stale_exception_after_threshold():
    old_bank = [_txn(txn_ref="OLD1", value_date=date(2026, 7, 1))]
    exceptions = classify_exceptions(old_bank, [], as_of=date(2026, 7, 14))
    assert exceptions[0].exception_type == ExceptionType.STALE


def test_high_value_forces_high_priority():
    big_bank = [_txn(txn_ref="BIG1", amount=Decimal("500000"))]
    exceptions = classify_exceptions(big_bank, [], as_of=date(2026, 7, 14))
    from src.exceptions.exception_handler import Priority
    assert exceptions[0].priority == Priority.HIGH


def test_record_hash_dedup_is_stable():
    t1 = _txn(txn_ref="H1")
    t2 = _txn(txn_ref="H1")
    assert t1.record_hash == t2.record_hash  # same logical txn -> same hash -> dedup works


if __name__ == "__main__":
    import traceback
    tests = [obj for name, obj in list(globals().items()) if name.startswith("test_")]
    passed, failed = 0, 0
    for t in tests:
        try:
            t()
            print(f"PASS: {t.__name__}")
            passed += 1
        except Exception:
            print(f"FAIL: {t.__name__}")
            traceback.print_exc()
            failed += 1
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
