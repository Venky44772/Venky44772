"""
Internal ledger parser.

The reconciliation engine matches bank-reported settlement data against
the organisation's own system-of-record ledger (e.g. the payments/core-
banking ledger that recorded each UPI/NEFT/RTGS/card transaction at
initiation time). This is a simple, stable internal format (we control
its schema), so it gets a lightweight dedicated parser rather than the
declarative mapping used for external bank CSVs.
"""

import csv
from datetime import datetime
from decimal import Decimal
from typing import List

from src.normalization.schema import (
    NormalizedTransaction, SourceFormat, RailType, DebitCredit,
)


def parse_internal_ledger(file_path: str) -> List[NormalizedTransaction]:
    results: List[NormalizedTransaction] = []
    with open(file_path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader):
            vdate = datetime.strptime(row["txn_date"].strip(), "%Y-%m-%d").date()
            results.append(NormalizedTransaction(
                source_format=SourceFormat.INTERNAL_LEDGER,
                source_file=file_path,
                bank_code=row["bank_code"].strip(),
                account_number=row["account_number"].strip(),
                rail=RailType(row["rail"].strip().upper()),
                txn_ref=row["txn_ref"].strip(),
                value_date=vdate,
                booking_date=vdate,
                amount=Decimal(row["amount"].strip()),
                currency=row.get("currency", "INR").strip() or "INR",
                dc_indicator=DebitCredit(row["dc_indicator"].strip().upper()),
                narrative=row.get("narrative", ""),
                statement_line_id=f"LEDGER:{i+1}",
            ))
    return results
