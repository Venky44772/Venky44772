"""
ISO 20022 CAMT.053 (Bank-to-Customer Statement) parser.

CAMT.053 is XML. Reconciliation-relevant elements per <Ntry> (statement entry):
  <Amt>                 Amount (+ Ccy attribute)
  <CdtDbtInd>            CRDT / DBIT
  <BookgDt>/<ValDt>       Booking / value date
  <NtryDtls><TxDtls>
      <Refs><EndToEndId>  End-to-end reference (UPI/NEFT/RTGS reference
                          carries through here in real feeds)
      <RltdPties>         Counterparty name / account
      <RmtInf><Ustrd>     Unstructured remittance narrative

We use xml.etree.ElementTree (stdlib) with explicit namespace handling,
since CAMT.053 namespaces are version-specific
(urn:iso:std:iso:20022:tech:xsd:camt.053.001.0X) and vary by bank.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List
import xml.etree.ElementTree as ET

from src.normalization.schema import (
    NormalizedTransaction, SourceFormat, RailType, DebitCredit,
)

_RAIL_KEYWORDS = {
    "UPI": RailType.UPI,
    "NEFT": RailType.NEFT,
    "RTGS": RailType.RTGS,
    "IMPS": RailType.IMPS,
    "CARD": RailType.CARD,
    "POS": RailType.CARD,
}


def _strip_ns(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


def _local_find(elem, path_parts):
    """Namespace-agnostic descend, since XML namespace URIs vary by bank/version."""
    cur = elem
    for part in path_parts:
        nxt = None
        for child in cur:
            if _strip_ns(child.tag) == part:
                nxt = child
                break
        if nxt is None:
            return None
        cur = nxt
    return cur


def _local_findall(elem, tag):
    return [c for c in elem if _strip_ns(c.tag) == tag]


def _infer_rail(text: str) -> RailType:
    upper = (text or "").upper()
    for kw, rail in _RAIL_KEYWORDS.items():
        if kw in upper:
            return rail
    return RailType.OTHER


def _parse_date(s: str) -> date:
    return datetime.fromisoformat(s.split("T")[0]).date()


def parse_camt053(file_path: str, bank_code: str) -> List[NormalizedTransaction]:
    tree = ET.parse(file_path)
    root = tree.getroot()

    results: List[NormalizedTransaction] = []

    # Find <Stmt> anywhere under the document (namespace-agnostic)
    stmts = [e for e in root.iter() if _strip_ns(e.tag) == "Stmt"]
    for stmt in stmts:
        acct_elem = _local_find(stmt, ["Acct", "Id", "Othr", "Id"])
        account = acct_elem.text.strip() if acct_elem is not None and acct_elem.text else "UNKNOWN"

        entries = _local_findall(stmt, "Ntry")
        for idx, ntry in enumerate(entries):
            amt_elem = _local_find(ntry, ["Amt"])
            if amt_elem is None or not amt_elem.text:
                continue
            amount = Decimal(amt_elem.text)
            currency = amt_elem.attrib.get("Ccy", "INR")

            cdt_dbt_elem = _local_find(ntry, ["CdtDbtInd"])
            dc = DebitCredit.CREDIT if (cdt_dbt_elem is not None and cdt_dbt_elem.text == "CRDT") else DebitCredit.DEBIT

            val_dt_elem = _local_find(ntry, ["ValDt", "Dt"])
            bookg_dt_elem = _local_find(ntry, ["BookgDt", "Dt"])
            value_date = _parse_date(val_dt_elem.text) if val_dt_elem is not None and val_dt_elem.text else date.today()
            booking_date = _parse_date(bookg_dt_elem.text) if bookg_dt_elem is not None and bookg_dt_elem.text else value_date

            # Transaction details block (may contain multiple TxDtls per entry
            # for batch entries; we treat each as a separate CNT record)
            ntry_dtls_list = _local_findall(ntry, "NtryDtls")
            tx_dtls_all = []
            for nd in ntry_dtls_list:
                tx_dtls_all.extend(_local_findall(nd, "TxDtls"))
            if not tx_dtls_all:
                tx_dtls_all = [None]

            for j, tx in enumerate(tx_dtls_all):
                ref = f"{bank_code}-ENTRY-{idx}"
                narrative = ""
                counterparty_name = None
                counterparty_acct = None
                if tx is not None:
                    refs_elem = _local_find(tx, ["Refs"])
                    if refs_elem is not None:
                        e2e = _local_find(refs_elem, ["EndToEndId"])
                        if e2e is not None and e2e.text and e2e.text != "NOTPROVIDED":
                            ref = e2e.text
                    rmt_elem = _local_find(tx, ["RmtInf", "Ustrd"])
                    if rmt_elem is not None and rmt_elem.text:
                        narrative = rmt_elem.text
                    rltd = _local_find(tx, ["RltdPties"])
                    if rltd is not None:
                        dbtr = _local_find(rltd, ["Dbtr", "Nm"])
                        cdtr = _local_find(rltd, ["Cdtr", "Nm"])
                        counterparty_name = (cdtr.text if dc == DebitCredit.DEBIT and cdtr is not None
                                              else (dbtr.text if dbtr is not None else None))

                results.append(NormalizedTransaction(
                    source_format=SourceFormat.CAMT053,
                    source_file=file_path,
                    bank_code=bank_code,
                    account_number=account,
                    rail=_infer_rail(narrative),
                    txn_ref=ref,
                    value_date=value_date,
                    booking_date=booking_date,
                    amount=amount,
                    currency=currency,
                    dc_indicator=dc,
                    counterparty_account=counterparty_acct,
                    counterparty_name=counterparty_name,
                    narrative=narrative,
                    statement_line_id=f"{bank_code}:{account}:{idx}:{j}",
                ))

    return results
