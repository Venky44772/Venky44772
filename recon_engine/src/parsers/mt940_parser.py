"""
MT940 (SWIFT customer statement message) parser.

MT940 is a line-tag format. Relevant tags for reconciliation:
  :20:  Transaction Reference Number
  :25:  Account Identification
  :28C: Statement/sequence number
  :60F: Opening balance
  :61:  Statement line (one per transaction) - amount, D/C, value date
  :86:  Information to account owner (narrative, free text - bank specific
        sub-fields are packed in here, e.g. UTR/RRN for NEFT/RTGS/UPI)
  :62F: Closing balance

We do not use a generic SWIFT MT parsing library here (to keep the
pipeline dependency-light and auditable); the parser below implements the
tag-block grammar directly and is intentionally defensive: unknown tags
are skipped rather than raising, since real-world MT940 feeds vary by bank.
"""

import re
from datetime import date, datetime
from decimal import Decimal
from typing import List

from src.normalization.schema import (
    NormalizedTransaction, SourceFormat, RailType, DebitCredit,
)

_LINE61_RE = re.compile(
    r"^(?P<vdate>\d{6})(?P<mdate>\d{4})?(?P<dc>[CD]|RC|RD)"
    r"(?P<amount>\d+,\d{0,2})(?P<txncode>[A-Z0-9]{4})?"
    r"(?P<ref>\S+)?"
)

_RAIL_KEYWORDS = {
    "UPI": RailType.UPI,
    "NEFT": RailType.NEFT,
    "RTGS": RailType.RTGS,
    "IMPS": RailType.IMPS,
    "CARD": RailType.CARD,
    "POS": RailType.CARD,
}


def _parse_mt940_date(yymmdd: str, century_hint: int = 2000) -> date:
    yy, mm, dd = int(yymmdd[0:2]), int(yymmdd[2:4]), int(yymmdd[4:6])
    return date(century_hint + yy, mm, dd)


def _infer_rail(narrative: str) -> RailType:
    upper = narrative.upper()
    for kw, rail in _RAIL_KEYWORDS.items():
        if kw in upper:
            return rail
    return RailType.OTHER


def _extract_ref(narrative: str) -> str:
    """
    :86: narratives pack bank-specific sub-fields, commonly containing the
    UTR (NEFT/RTGS) or RRN (UPI/card) after markers such as UTR/RRN/REF.
    Falls back to the longest alnum token if no explicit marker is found.
    """
    m = re.search(r"(?:UTR|RRN|REF|REFNO)[:\-/]?\s*([A-Z0-9]{6,})", narrative.upper())
    if m:
        return m.group(1)
    tokens = re.findall(r"[A-Z0-9]{6,}", narrative.upper())
    return max(tokens, key=len) if tokens else narrative[:16]


def parse_mt940(file_path: str, bank_code: str) -> List[NormalizedTransaction]:
    with open(file_path, "r", encoding="utf-8") as fh:
        raw = fh.read()

    # Split into per-statement blocks on :20: (transaction reference)
    lines = raw.splitlines()
    account = ""
    results: List[NormalizedTransaction] = []

    pending_line61 = None
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith(":25:"):
            account = line[4:].strip()
        elif line.startswith(":61:"):
            pending_line61 = line[4:]
        elif line.startswith(":86:") and pending_line61 is not None:
            narrative = line[4:].strip()
            m = _LINE61_RE.match(pending_line61)
            if not m:
                pending_line61 = None
                continue
            vdate = _parse_mt940_date(m.group("vdate"))
            dc_raw = m.group("dc")
            dc = DebitCredit.CREDIT if dc_raw in ("C", "RC") else DebitCredit.DEBIT
            amount = Decimal(m.group("amount").replace(",", "."))
            ref = _extract_ref(narrative)
            rail = _infer_rail(narrative)

            results.append(NormalizedTransaction(
                source_format=SourceFormat.MT940,
                source_file=file_path,
                bank_code=bank_code,
                account_number=account,
                rail=rail,
                txn_ref=ref,
                value_date=vdate,
                booking_date=vdate,
                amount=amount,
                currency="INR",
                dc_indicator=dc,
                narrative=narrative,
                statement_line_id=f"{bank_code}:{account}:{len(results)+1}",
            ))
            pending_line61 = None

    return results
