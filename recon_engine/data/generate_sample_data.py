"""
Generates simulated multi-bank settlement data:
  - HDFC MT940 statement (UPI, NEFT, RTGS mix)
  - ICICI CAMT.053 XML statement (UPI, RTGS, card mix)
  - AXIS bank CSV export (NEFT, IMPS)
  - KOTAK bank CSV export (UPI, card)
  - internal_ledger.csv (system-of-record, all rails/banks)

Deliberately engineered scenarios so the demo run exercises every stage
of the matching engine and every exception category:
  1. Perfect exact matches (majority of records)
  2. Same-ref, small amount difference within tolerance (bank fee rounding)
  3. Same-ref, amount outside tolerance -> falls through, becomes exception
  4. Bank-only record (unposted ledger entry)
  5. Ledger-only record (payment failed/reversed at rail)
  6. No common reference on CSV feed but unambiguous amount+date -> fuzzy match
  7. Duplicate-looking ledger entries (same ref/amount twice)
  8. A malformed source file to demonstrate ingestion error handling
"""

import random

random.seed(42)

# ---------------------------------------------------------------------
# 1. HDFC MT940
# ---------------------------------------------------------------------
mt940_lines = [
":20:HDFCSTMT20260714",
":25:HDFC00998877",
":28C:00001/001",
":60F:C260713INR1500000,00",
":61:2607140714C15000,00N062UPI2607141234567890",
":86:UPI/RRN:UPI2607141234567890/John Traders/Payment for invoice 991",
":61:2607140714C250000,00N062RTG2607149988776655",
":86:RTGS/UTR:RTG2607149988776655/Sunrise Exports/Settlement RTGS",
":61:2607140714D75000,00N062NFT2607145566778899",
":86:NEFT/UTR:NFT2607145566778899/Vendor Payments Ltd/Payout batch 44",
":61:2607140714C12500,00N062UPI2607140001112223",
":86:UPI/RRN:UPI2607140001112223/Retail Customer/Small ticket purchase",
":61:2607140714C500000,00N062RTG2607145550001112",
":86:RTGS/UTR:RTG2607145550001112/Bank-Only-NoLedger/Unmatched settlement test",
":62F:C260714INR2200500,00",
]
with open("mt940_hdfc_20260714.sta", "w") as f:
    f.write("\n".join(mt940_lines) + "\n")

# ---------------------------------------------------------------------
# 2. ICICI CAMT.053
# ---------------------------------------------------------------------
camt_xml = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">
  <BkToCstmrStmt>
    <Stmt>
      <Id>ICICI-STMT-20260714</Id>
      <Acct><Id><Othr><Id>ICIC0011223</Id></Othr></Id></Acct>
      <Ntry>
        <Amt Ccy="INR">88000.00</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd>
        <BookgDt><Dt>2026-07-14</Dt></BookgDt>
        <ValDt><Dt>2026-07-14</Dt></ValDt>
        <NtryDtls>
          <TxDtls>
            <Refs><EndToEndId>ICICIRTGS7700011122</EndToEndId></Refs>
            <RltdPties><Dbtr><Nm>Orion Logistics</Nm></Dbtr></RltdPties>
            <RmtInf><Ustrd>RTGS settlement for freight contract</Ustrd></RmtInf>
          </TxDtls>
        </NtryDtls>
      </Ntry>
      <Ntry>
        <Amt Ccy="INR">4599.50</Amt>
        <CdtDbtInd>DBIT</CdtDbtInd>
        <BookgDt><Dt>2026-07-14</Dt></BookgDt>
        <ValDt><Dt>2026-07-14</Dt></ValDt>
        <NtryDtls>
          <TxDtls>
            <Refs><EndToEndId>ICICICARD5544332211</EndToEndId></Refs>
            <RltdPties><Cdtr><Nm>QuickMart POS</Nm></Cdtr></RltdPties>
            <RmtInf><Ustrd>CARD POS purchase settlement</Ustrd></RmtInf>
          </TxDtls>
        </NtryDtls>
      </Ntry>
      <Ntry>
        <Amt Ccy="INR">21000.00</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd>
        <BookgDt><Dt>2026-07-14</Dt></BookgDt>
        <ValDt><Dt>2026-07-14</Dt></ValDt>
        <NtryDtls>
          <TxDtls>
            <Refs><EndToEndId>ICICIUPI9988001122</EndToEndId></Refs>
            <RltdPties><Dbtr><Nm>Freelancer Payout</Nm></Dbtr></RltdPties>
            <RmtInf><Ustrd>UPI collect request settlement, fee adjusted</Ustrd></RmtInf>
          </TxDtls>
        </NtryDtls>
      </Ntry>
      <Ntry>
        <Amt Ccy="INR">150000.00</Amt>
        <CdtDbtInd>DBIT</CdtDbtInd>
        <BookgDt><Dt>2026-07-14</Dt></BookgDt>
        <ValDt><Dt>2026-07-14</Dt></ValDt>
        <NtryDtls>
          <TxDtls>
            <Refs><EndToEndId>ICICIRTGS3300998877</EndToEndId></Refs>
            <RltdPties><Cdtr><Nm>Wrong-Amount-Test</Nm></Cdtr></RltdPties>
            <RmtInf><Ustrd>RTGS payout, amount mismatch test case</Ustrd></RmtInf>
          </TxDtls>
        </NtryDtls>
      </Ntry>
    </Stmt>
  </BkToCstmrStmt>
</Document>
"""
with open("camt053_icici_20260714.xml", "w") as f:
    f.write(camt_xml)

# ---------------------------------------------------------------------
# 3. AXIS bank CSV (debit/credit columns) - NEFT/IMPS, no reliable ref
#    for one row to force fuzzy match; includes a duplicate pair.
# ---------------------------------------------------------------------
axis_rows = [
    "TxnDate,AccountNo,PaymentMode,UTR_RRN,DebitAmt,CreditAmt,Description",
    "14-07-2026,AXIS7788990011,NEFT,AXISNEFT001122,,64200.00,NEFT credit from Regional Distributor",
    "14-07-2026,AXIS7788990011,IMPS,AXISIMPS334455,9800.00,,IMPS payout to contractor",
    "14-07-2026,AXIS7788990011,NEFT,,32000.00,,NEFT debit no reference captured by core switch",
    "14-07-2026,AXIS7788990011,NEFT,AXISDUPREF9999,15000.00,,Vendor settlement batch A",
    "14-07-2026,AXIS7788990011,NEFT,AXISDUPREF9999,15000.00,,Vendor settlement batch A duplicate row",
]
with open("axis_bank_20260714.csv", "w") as f:
    f.write("\n".join(axis_rows) + "\n")

# ---------------------------------------------------------------------
# 4. KOTAK bank CSV (signed amount) - UPI/CARD
# ---------------------------------------------------------------------
kotak_rows = [
    "ValueDate,Account,Channel,ReferenceNo,Amount,Narrative",
    "2026-07-14,KOTAK1122334455,UPI,KOTAKUPI778899,18750.00,UPI merchant settlement",
    "2026-07-14,KOTAK1122334455,CARD,KOTAKCARD556677,-2999.00,Card POS refund reversal",
    "2026-07-14,KOTAK1122334455,UPI,KOTAKUPI990011,-500.00,UPI small debit test ledger-only",
]
with open("kotak_bank_20260714.csv", "w") as f:
    f.write("\n".join(kotak_rows) + "\n")

# ---------------------------------------------------------------------
# 5. Malformed file to demonstrate ingestion error handling
# ---------------------------------------------------------------------
with open("malformed_feed_20260714.csv", "w") as f:
    f.write("this,is,not,a,valid,bank,profile\n1,2,3,4,5,6,7\n")

# ---------------------------------------------------------------------
# 6. Internal ledger (system of record) - counterpart entries
# ---------------------------------------------------------------------
ledger_rows = [
    "txn_date,bank_code,account_number,rail,txn_ref,amount,dc_indicator,currency,narrative",
    # HDFC exact matches
    "2026-07-14,HDFC,HDFC00998877,UPI,UPI2607141234567890,15000.00,C,INR,Invoice 991 payout",
    "2026-07-14,HDFC,HDFC00998877,RTGS,RTG2607149988776655,250000.00,C,INR,Sunrise Exports RTGS",
    "2026-07-14,HDFC,HDFC00998877,NEFT,NFT2607145566778899,75000.00,D,INR,Vendor payout batch 44",
    "2026-07-14,HDFC,HDFC00998877,UPI,UPI2607140001112223,12500.00,C,INR,Retail small ticket",
    # HDFC bank-only (RTG2607145550001112) intentionally NOT in ledger
    # ICICI exact + tolerant matches
    "2026-07-14,ICICI,ICIC0011223,RTGS,ICICIRTGS7700011122,88000.00,C,INR,Orion Logistics freight",
    "2026-07-14,ICICI,ICIC0011223,CARD,ICICICARD5544332211,4599.50,D,INR,QuickMart POS purchase",
    "2026-07-14,ICICI,ICIC0011223,UPI,ICICIUPI9988001122,21050.00,C,INR,Freelancer payout gross (fee diff 50)",
    "2026-07-14,ICICI,ICIC0011223,RTGS,ICICIRTGS3300998877,152500.00,D,INR,RTGS payout - ledger shows different amount",
    # AXIS: exact, exact, and one with no ref on bank side but unique amount+date for fuzzy match
    "2026-07-14,AXIS,AXIS7788990011,NEFT,AXISNEFT001122,64200.00,C,INR,Regional Distributor NEFT",
    "2026-07-14,AXIS,AXIS7788990011,IMPS,AXISIMPS334455,9800.00,D,INR,Contractor IMPS payout",
    "2026-07-14,AXIS,AXIS7788990011,NEFT,LEDGERNEFTAX778,32000.00,D,INR,NEFT debit matching by amount only",
    # Note: AXISDUPREF9999 intentionally has NO ledger counterpart, so both
    # bank-side duplicate rows remain unmatched and trigger DUPLICATE_SUSPECT.
    # KOTAK
    "2026-07-14,KOTAK,KOTAK1122334455,UPI,KOTAKUPI778899,18750.00,C,INR,UPI merchant settlement",
    "2026-07-14,KOTAK,KOTAK1122334455,CARD,KOTAKCARD556677,2999.00,D,INR,Card POS refund reversal",
    # Ledger-only: a payment initiated but never confirmed by bank (failed/reversed)
    "2026-07-11,HDFC,HDFC00998877,RTGS,RTGFAILEDNOTINBANK01,300000.00,D,INR,RTGS payout failed at rail - stale test",
    "2026-07-14,KOTAK,KOTAK1122334455,UPI,KOTAKUPI-LEDGERONLY-1,4100.00,D,INR,UPI debit not confirmed by bank yet",
]
with open("internal_ledger_20260714.csv", "w") as f:
    f.write("\n".join(ledger_rows) + "\n")

print("Sample data generated.")
