"""
Bank-specific CSV parser.

Unlike MT940/CAMT.053 (standardized), CSV exports are bank-proprietary:
column names, date formats, and D/C conventions differ per bank. Rather
than hard-coding per-bank logic, we use a declarative column-mapping
config per bank (see BANK_CSV_PROFILES) — adding a new bank's CSV feed
is a config change, not a code change. This mirrors how production
reconciliation platforms onboard new source banks via mapping templates
rather than bespoke parsers.
"""

import csv
from datetime import date, datetime
from decimal import Decimal
from typing import List, Dict, Any

from src.normalization.schema import (
    NormalizedTransaction, SourceFormat, RailType, DebitCredit,
)

_RAIL_MAP = {
    "UPI": RailType.UPI, "NEFT": RailType.NEFT, "RTGS": RailType.RTGS,
    "IMPS": RailType.IMPS, "CARD": RailType.CARD, "POS": RailType.CARD,
}

# Declarative per-bank column mapping. `amount_sign_col` describes how
# debit/credit is encoded: either a single signed amount column, or
# separate debit/credit columns, or a type-flag column.
BANK_CSV_PROFILES: Dict[str, Dict[str, Any]] = {
    "AXIS": {
        "date_col": "TxnDate", "date_fmt": "%d-%m-%Y",
        "ref_col": "UTR_RRN", "rail_col": "PaymentMode",
        "narrative_col": "Description", "account_col": "AccountNo",
        "amount_mode": "debit_credit_cols",
        "debit_col": "DebitAmt", "credit_col": "CreditAmt",
    },
    "KOTAK": {
        "date_col": "ValueDate", "date_fmt": "%Y-%m-%d",
        "ref_col": "ReferenceNo", "rail_col": "Channel",
        "narrative_col": "Narrative", "account_col": "Account",
        "amount_mode": "signed_amount",
        "amount_col": "Amount",   # negative = debit, positive = credit
    },
}


def _infer_rail(text: str) -> RailType:
    return _RAIL_MAP.get((text or "").strip().upper(), RailType.OTHER)


def parse_bank_csv(file_path: str, bank_code: str) -> List[NormalizedTransaction]:
    profile = BANK_CSV_PROFILES.get(bank_code)
    if profile is None:
        raise ValueError(
            f"No CSV column-mapping profile registered for bank '{bank_code}'. "
            f"Add one to BANK_CSV_PROFILES before ingesting this feed."
        )

    results: List[NormalizedTransaction] = []
    with open(file_path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader):
            vdate = datetime.strptime(row[profile["date_col"]].strip(), profile["date_fmt"]).date()

            if profile["amount_mode"] == "debit_credit_cols":
                debit_raw = row.get(profile["debit_col"], "").strip()
                credit_raw = row.get(profile["credit_col"], "").strip()
                if credit_raw:
                    amount, dc = Decimal(credit_raw), DebitCredit.CREDIT
                else:
                    amount, dc = Decimal(debit_raw or "0"), DebitCredit.DEBIT
            else:  # signed_amount
                raw_amt = Decimal(row[profile["amount_col"]].strip())
                amount = abs(raw_amt)
                dc = DebitCredit.CREDIT if raw_amt >= 0 else DebitCredit.DEBIT

            rail_raw = row.get(profile["rail_col"], "")
            results.append(NormalizedTransaction(
                source_format=SourceFormat.BANK_CSV,
                source_file=file_path,
                bank_code=bank_code,
                account_number=row.get(profile["account_col"], "UNKNOWN"),
                rail=_infer_rail(rail_raw),
                txn_ref=row.get(profile["ref_col"], "").strip(),
                value_date=vdate,
                booking_date=vdate,
                amount=amount,
                currency="INR",
                dc_indicator=dc,
                narrative=row.get(profile["narrative_col"], ""),
                statement_line_id=f"{bank_code}:{i+1}",
            ))
    return results
