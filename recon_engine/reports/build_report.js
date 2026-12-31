const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, AlignmentType, LevelFormat, PageBreak,
  TableOfContents, Header, Footer, PageNumber, NumberFormat,
} = require("docx");
const fs = require("fs");

const NAVY = "1F3864";
const ACCENT = "2E74B5";
const LIGHTGREY = "F2F2F2";
const DARKGREY = "595959";
const GREEN = "1E7B34";
const RED = "B00020";
const AMBER = "B36B00";

const FONT = "Calibri";
const MONO = "Consolas";

function H1(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    spacing: { before: 400, after: 200 },
    children: [new TextRun({ text, bold: true, color: NAVY, size: 30 })],
  });
}
function H2(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_2,
    spacing: { before: 300, after: 150 },
    children: [new TextRun({ text, bold: true, color: ACCENT, size: 24 })],
  });
}
function H3(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_3,
    spacing: { before: 200, after: 100 },
    children: [new TextRun({ text, bold: true, color: DARKGREY, size: 21 })],
  });
}
function P(text, opts = {}) {
  return new Paragraph({
    spacing: { after: 160, line: 276 },
    children: [new TextRun({ text, size: 21, font: FONT, ...opts })],
  });
}
function Bullet(text, level = 0) {
  return new Paragraph({
    bullet: { level },
    spacing: { after: 80, line: 270 },
    children: [new TextRun({ text, size: 21, font: FONT })],
  });
}
function Code(text) {
  return new Paragraph({
    shading: { type: ShadingType.CLEAR, fill: "F5F5F5" },
    spacing: { before: 100, after: 160 },
    border: { top: { style: BorderStyle.SINGLE, size: 2, color: "CCCCCC" },
              bottom: { style: BorderStyle.SINGLE, size: 2, color: "CCCCCC" },
              left: { style: BorderStyle.SINGLE, size: 2, color: "CCCCCC" },
              right: { style: BorderStyle.SINGLE, size: 2, color: "CCCCCC" } },
    children: text.split("\n").map((line, i) => new TextRun({
      text: line || " ", font: MONO, size: 18, break: i === 0 ? 0 : 1,
    })),
  });
}

function cell(text, { bold = false, fill = null, color = "000000", width, align = AlignmentType.LEFT } = {}) {
  return new TableCell({
    width: width ? { size: width, type: WidthType.DXA } : undefined,
    shading: fill ? { type: ShadingType.CLEAR, fill } : undefined,
    margins: { top: 80, bottom: 80, left: 120, right: 120 },
    children: [new Paragraph({
      alignment: align,
      children: [new TextRun({ text: String(text), bold, size: 19, font: FONT, color })],
    })],
  });
}

function dataTable(headers, rows, colWidths) {
  const total = colWidths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths: colWidths,
    rows: [
      new TableRow({
        tableHeader: true,
        children: headers.map((h, i) => cell(h, { bold: true, fill: NAVY, color: "FFFFFF", width: colWidths[i] })),
      }),
      ...rows.map((r, ridx) => new TableRow({
        children: r.map((v, i) => cell(v, { fill: ridx % 2 === 0 ? "FFFFFF" : LIGHTGREY, width: colWidths[i] })),
      })),
    ],
  });
}

// ---------------------------------------------------------------------
const summary = JSON.parse(fs.readFileSync("../outputs/reconciliation_summary.json", "utf8"));

const doc = new Document({
  styles: {
    default: { document: { run: { font: FONT, size: 21 } } },
  },
  numbering: {
    config: [{
      reference: "bullet-list",
      levels: [{ level: 0, format: LevelFormat.BULLET, text: "\u2022", alignment: AlignmentType.LEFT }],
    }],
  },
  sections: [
    // ---------------- TITLE PAGE ----------------
    {
      properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1080, left: 1260, right: 1260 } } },
      children: [
        // Top accent rule + eyebrow
        new Paragraph({
          spacing: { before: 1600, after: 0 },
          border: { bottom: { style: BorderStyle.SINGLE, size: 18, color: NAVY, space: 12 } },
          children: [new TextRun({ text: "", size: 2 })],
        }),
        new Paragraph({
          spacing: { before: 220, after: 0 },
          children: [new TextRun({
            text: "TECHNICAL DESIGN & IMPLEMENTATION REPORT",
            bold: true, size: 18, color: ACCENT, allCaps: true, characterSpacing: 24,
          })],
        }),

        new Paragraph({ spacing: { before: 700 }, children: [] }),
        new Paragraph({
          spacing: { after: 60 },
          children: [new TextRun({ text: "Automated Reconciliation Engine", bold: true, size: 56, color: NAVY })],
        }),
        new Paragraph({
          spacing: { before: 100, after: 0 },
          children: [new TextRun({ text: "for Multi-Bank Settlement Systems", bold: true, size: 32, color: ACCENT })],
        }),

        new Paragraph({
          spacing: { before: 500, after: 0 },
          border: { top: { style: BorderStyle.SINGLE, size: 4, color: "CCCCCC", space: 12 } },
          children: [new TextRun({ text: "", size: 2 })],
        }),
        new Paragraph({
          spacing: { before: 260, after: 60 },
          children: [new TextRun({
            text: "Ingestion \u00B7 Normalisation \u00B7 Matching \u00B7 Exception Handling",
            size: 21, color: DARKGREY, bold: true,
          })],
        }),
        new Paragraph({
          spacing: { after: 0 },
          children: [new TextRun({
            text: "Covering MT940, ISO 20022 CAMT.053 and bank-proprietary CSV formats across UPI, NEFT, RTGS, IMPS and card rails",
            size: 20, color: DARKGREY, italics: true,
          })],
        }),

        // Spacer pushing the author/date block to the lower third of the page
        new Paragraph({ spacing: { before: 3600 }, children: [] }),
        new Paragraph({
          spacing: { after: 0 },
          border: { top: { style: BorderStyle.SINGLE, size: 4, color: "CCCCCC", space: 8 } },
          children: [new TextRun({ text: "", size: 2 })],
        }),
        new Paragraph({
          spacing: { before: 220, after: 40 },
          children: [new TextRun({ text: "PREPARED BY", bold: true, size: 16, color: ACCENT, allCaps: true, characterSpacing: 20 })],
        }),
        new Paragraph({
          spacing: { after: 40 },
          children: [new TextRun({ text: "Venkatesh Sanka", bold: true, size: 28, color: NAVY })],
        }),
        new Paragraph({
          spacing: { after: 260 },
          children: [new TextRun({ text: "Author \u2013 Reconciliation Engine Design", size: 19, color: DARKGREY })],
        }),
        new Paragraph({
          spacing: { after: 0 },
          children: [new TextRun({ text: "July 2026", size: 19, color: DARKGREY })],
        }),
      ],
    },

    // ---------------- BODY ----------------
    {
      properties: {
        page: { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1080, left: 1080, right: 1080 } },
      },
      headers: {
        default: new Header({
          children: [new Paragraph({
            alignment: AlignmentType.RIGHT,
            children: [new TextRun({ text: "Multi-Bank Settlement Reconciliation Engine", size: 16, color: DARKGREY })],
          })],
        }),
      },
      footers: {
        default: new Footer({
          children: [new Paragraph({
            alignment: AlignmentType.CENTER,
            children: [
              new TextRun({ text: "Page ", size: 16, color: DARKGREY }),
              new TextRun({ children: [PageNumber.CURRENT], size: 16, color: DARKGREY }),
              new TextRun({ text: " of ", size: 16, color: DARKGREY }),
              new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 16, color: DARKGREY }),
            ],
          })],
        }),
      },
      children: [
        H1("1. Executive Summary"),
        P("This report presents the design, implementation, and validation of an automated reconciliation engine for multi-bank settlement systems. The engine ingests bank-reported settlement data in three distinct formats \u2014 SWIFT MT940, ISO 20022 CAMT.053 (XML), and bank-proprietary CSV exports \u2014 normalises them into a single canonical schema, and reconciles them against an internal system-of-record ledger across UPI, NEFT, RTGS, IMPS and card payment rails."),
        P("The solution was built and executed end-to-end against simulated multi-bank data (HDFC via MT940, ICICI via CAMT.053, AXIS and KOTAK via CSV) engineered to exercise every matching scenario and exception category a production settlement-ops team would encounter: exact matches, tolerance-based matches, reference-less fuzzy matches, amount mismatches, duplicate bookings, stale breaks, and malformed source files."),
        P(`On the demo run, the engine processed ${summary.totals.bank_side_records} bank-side and ${summary.totals.ledger_side_records} ledger-side records, achieving a ${summary.totals.match_rate_pct}% straight-through match rate, and classified the remaining breaks into a prioritised exception queue rather than a flat unmatched list \u2014 mirroring how a production settlement-operations team would triage them.`),
        H2("Key outcomes"),
        Bullet("Format-agnostic core: matching and exception logic never see MT940 tags or CAMT XML paths \u2014 only the canonical schema \u2014 so adding a new bank or format touches only the ingestion layer."),
        Bullet("Three-stage matching (exact \u2192 tolerant \u2192 unambiguous fuzzy) that never guesses: ambiguous candidates are deliberately left as exceptions rather than risking a false match."),
        Bullet("Exceptions are classified, prioritised (value + age) and routed to named ops queues with a suggested next action, not just listed as \u201Cunmatched.\u201D"),
        Bullet("Idempotent ingestion (stable per-record hashing) so pipeline re-runs never double-count."),
        Bullet("Defensive ingestion: a malformed/unmapped source file fails gracefully and is reported, without halting the batch."),

        H1("2. Problem Statement Revisited"),
        P("The brief calls for an automated reconciliation engine for multi-bank settlement systems, covering four explicit requirements. Each is restated below alongside where it is addressed in this solution, to confirm full coverage before describing the design in depth."),
        dataTable(
          ["Requirement", "Where addressed"],
          [
            ["Ingest multiple banking formats: MT940, ISO 20022 CAMT.053, bank-specific CSV", "Section 4.1 \u2013 three dedicated parsers, \u00A75.1"],
            ["Simulated financial data across formats", "Section 4.1 \u2013 generated multi-bank dataset, \u00A76"],
            ["Design ingestion, normalisation, matching and exception-handling pipelines", "Sections 4.1\u20134.4 \u2013 full pipeline architecture"],
            ["Reconcile high-volume transaction data across UPI, NEFT, RTGS and card networks", "Section 3 (rail modelling), \u00A76 (results across all four rails + IMPS)"],
            ["Clean, logical structure and proper documentation", "Section 4 (module boundaries), inline code documentation, \u00A78 (testing)"],
            ["Alignment with industry best practices", "Section 7"],
          ],
          [6200, 3600],
        ),

        H1("3. Domain Model: What \u201CReconciliation\u201D Means Here"),
        P("Settlement reconciliation compares two independent records of the same economic event: what the bank reports it moved (the bank statement) versus what the organisation's own systems recorded it initiating or expecting (the internal ledger). A discrepancy between the two \u2014 a \u201Cbreak\u201D \u2014 can mean a failed payment, a duplicate booking, a timing difference, a fee/FX rounding difference, or a genuine operational error. The engine's job is to auto-resolve the majority of transactions with high confidence and surface only genuine breaks for human review."),
        H3("Payment rails modelled"),
        dataTable(
          ["Rail", "Settlement characteristics relevant to matching"],
          [
            ["UPI", "Near-real-time, RRN as unique reference, high volume / low value, narrow date tolerance."],
            ["NEFT", "Batched settlement (half-hourly/T+0), UTR as reference, occasional bank-side fee deduction causing small amount deltas."],
            ["RTGS", "Real-time gross settlement, high value, UTR reference, amount must match exactly or be flagged \u2014 tolerance kept tight."],
            ["IMPS", "Real-time, 24x7, reference format varies by bank, sometimes absent in CSV exports \u2192 fuzzy match candidate."],
            ["Card / POS", "Auth code as reference, settlement can lag capture by T+1\u2013T+2, refunds/reversals appear as separate signed entries."],
          ],
          [2000, 7800],
        ),

        H1("4. Architecture"),
        P("The pipeline follows a strict four-stage flow, chosen so each stage has a single responsibility and can be tested, scaled, and replaced independently:"),
        Code("INGEST  -->  NORMALISE  -->  MATCH  -->  CLASSIFY EXCEPTIONS  -->  REPORT\n(per-format         (canonical        (staged           (triaged, prioritised\n parsers)            schema)          matching)         ops queue)"),

        H2("4.1 Ingestion layer"),
        P("Three parsers, one per source format, each independently testable and independently replaceable:"),
        Bullet("MT940 parser (src/parsers/mt940_parser.py) \u2014 implements the SWIFT tag-block grammar directly (:20:, :25:, :61:, :86:, :62F:) via a defensive line-based state machine. Unknown tags are skipped rather than raising, since real MT940 feeds vary by issuing bank. The reference (UTR/RRN) and rail (UPI/NEFT/RTGS/etc.) are extracted from the free-text :86: narrative using pattern matching, since MT940 has no structured field for either."),
        Bullet("CAMT.053 parser (src/parsers/camt053_parser.py) \u2014 parses the ISO 20022 XML using namespace-agnostic element traversal, because CAMT.053 namespace URIs are version- and bank-specific (camt.053.001.02 through .001.08 all appear in production). Reads EndToEndId as the structured reference field \u2014 a genuine advantage of ISO 20022 over MT940, since the reference does not need to be extracted from free text."),
        Bullet("Bank CSV parser (src/parsers/csv_parser.py) \u2014 CSV exports are bank-proprietary with no common schema. Rather than hard-coding per-bank logic, each bank is onboarded via a declarative column-mapping profile (BANK_CSV_PROFILES) describing date format, reference column, and whether amounts are signed or split into debit/credit columns. Onboarding a new bank's CSV feed is a configuration change, not a code change \u2014 the same pattern used by production reconciliation platforms for proprietary feed onboarding."),
        Bullet("Ledger parser (src/parsers/ledger_parser.py) \u2014 lightweight parser for the internal system-of-record CSV, since its schema is internally controlled and stable."),
        P("Ingestion is defensive at the batch level: each source file is parsed independently inside a try/except boundary. A malformed file or an unmapped bank profile is caught, logged, and reported in a dedicated failed-ingestions output \u2014 it does not abort the rest of the batch. This was validated in the demo run (\u00A76) with a deliberately malformed CSV feed."),

        H2("4.2 Normalisation layer"),
        P("All three formats converge on one Canonical Normalized Transaction (CNT) schema (src/normalization/schema.py). This is the single most important structural decision in the design: the matching and exception-handling stages are written once, against the canonical schema, and never need to know which source format a record came from."),
        dataTable(
          ["Field", "Purpose"],
          [
            ["bank_code, account_number", "Identify the settlement account / counterparty bank"],
            ["rail", "UPI / NEFT / RTGS / IMPS / CARD / OTHER \u2014 enables per-rail tolerance and reporting"],
            ["txn_ref", "UTR / RRN / auth code \u2014 primary deterministic matching key"],
            ["amount (Decimal), currency, dc_indicator", "Decimal (never float) to avoid floating-point reconciliation errors; amount_signed folds debit/credit into one signed value for net-settlement checks"],
            ["value_date, booking_date", "Support date-window tolerant matching (settlement lag, batch cut-offs)"],
            ["record_hash", "SHA-256 fingerprint of the logical transaction, used for idempotent re-ingestion"],
          ],
          [3200, 6600],
        ),
        P("Design rationale: monetary amounts are stored as Python Decimal, constructed from the original string representation, never float \u2014 float arithmetic on currency is a well-known source of spurious reconciliation breaks at scale. record_hash is a stable fingerprint over the logical transaction (not a random UUID), so re-running the pipeline on the same source file twice \u2014 an expected operational event (retries, replays) \u2014 does not create duplicate records; this is enforced in the orchestrator's dedupe step and verified by a unit test."),

        H2("4.3 Matching engine"),
        P("Matching runs in three ordered stages, from strict/cheap to loose/expensive, deliberately structured so nothing is guessed (src/matching/matching_engine.py):"),
        H3("Stage 1 \u2014 Exact"),
        P("Keys on (bank_code, rail, txn_ref, amount, dc_indicator) via a hash-indexed lookup, O(n) overall. This resolves the majority of well-formed transactions where both sides agree exactly \u2014 the common case for UPI/RTGS with structured references."),
        H3("Stage 2 \u2014 Reference-tolerant"),
        P("For records sharing (bank_code, rail, txn_ref) but not matched exactly, allows a configurable amount tolerance (absorbs bank fee deductions / FX rounding) and a date window (absorbs settlement-cycle lag, e.g. NEFT batch cut-offs). Tolerance and window are configurable per deployment, not hard-coded, since risk appetite differs by rail (RTGS should generally run tighter tolerance than UPI)."),
        H3("Stage 3 \u2014 Unambiguous fuzzy"),
        P("For records with no reliable common reference at all \u2014 common with legacy bank CSV exports where the reference field is sometimes blank \u2014 matches on (bank_code, rail, amount exact, dc_indicator, date within window), but only when exactly one ledger candidate satisfies the criteria. If more than one candidate matches, the engine deliberately does not pick one: both records fall through to exceptions for human review."),
        P("This \u201Cnever guess when ambiguous\u201D principle is the core safety property of the matcher: a false-positive match is worse than an exception, because it silently hides a real settlement break instead of surfacing it. This was validated directly in unit tests (test_fuzzy_ambiguous_candidates_not_matched)."),

        H2("4.4 Exception handling"),
        P("Everything left unmatched after Stage 3 is classified, not just listed (src/exceptions/exception_handler.py):"),
        dataTable(
          ["Category", "Likely root cause", "Suggested action"],
          [
            ["BANK_ONLY", "Bank reports it; ledger doesn't have it yet", "Check for delayed/batched ledger posting before escalating"],
            ["LEDGER_ONLY", "Ledger has it; bank hasn't confirmed", "Await next settlement cycle; escalate to rail-status enquiry if stale"],
            ["AMOUNT_MISMATCH*", "Same reference, amount outside tolerance", "Manual review \u2014 both entries retained as linked bank-only/ledger-only pair"],
            ["DUPLICATE_SUSPECT", "Same rail/reference/amount appears more than once on one side", "Verify against source statement/audit trail before any reversal"],
            ["STALE", "BANK_ONLY / LEDGER_ONLY older than SLA threshold", "Escalates in severity \u2014 unresolved breaks compound risk"],
          ],
          [2600, 3800, 2800],
        ),
        P("*Amount-mismatch pairs beyond tolerance are intentionally not auto-linked into a single \u201Cmismatch\u201D exception \u2014 they surface as a linked bank-only and ledger-only pair, which is safer for an ops reviewer who needs to independently confirm both amounts rather than trust an automatic pairing decision."),
        P("Each exception is assigned a priority (HIGH / MEDIUM / LOW) driven by transaction value and age \u2014 high-value breaks and breaches of the staleness SLA are always HIGH \u2014 and routed to a named owning queue (e.g. \u201CSettlement Ops \u2013 Duplicates\u201D), so downstream ticketing systems or human reviewers can act without re-deriving triage logic."),

        new Paragraph({ children: [new PageBreak()] }),
        H1("5. Data Model Reference"),
        H2("5.1 Source format \u2192 canonical field mapping"),
        dataTable(
          ["Canonical field", "MT940 source", "CAMT.053 source", "Bank CSV source"],
          [
            ["txn_ref", "Extracted from :86: narrative (UTR/RRN pattern)", "TxDtls/Refs/EndToEndId (structured)", "Configured reference column per bank profile"],
            ["amount / dc_indicator", ":61: amount + C/D indicator", "Ntry/Amt + CdtDbtInd", "Signed amount column, or split Debit/Credit columns per profile"],
            ["value_date", ":61: value date (YYMMDD)", "Ntry/ValDt/Dt (ISO date)", "Configured date column + format per profile"],
            ["rail", "Inferred from :86: narrative keywords", "Inferred from RmtInf/Ustrd keywords", "Configured rail/channel column per profile"],
            ["narrative", ":86: free text", "RmtInf/Ustrd", "Configured description column"],
          ],
          [2000, 2400, 2400, 2400],
        ),

        H1("6. Demo Run: Results"),
        P("The engine was executed end-to-end against the simulated dataset described in Section 2, comprising an HDFC MT940 statement, an ICICI CAMT.053 XML statement, AXIS and KOTAK CSV exports, one deliberately malformed/unmapped CSV feed, and a matching internal ledger extract."),
        H2("6.1 Summary metrics"),
        dataTable(
          ["Metric", "Value"],
          [
            ["Bank-side records ingested", String(summary.totals.bank_side_records)],
            ["Ledger-side records ingested", String(summary.totals.ledger_side_records)],
            ["Matched pairs", String(summary.totals.matched_pairs)],
            ["Match rate", summary.totals.match_rate_pct + "%"],
            ["Unmatched / exception records", String(summary.totals.unmatched_exceptions)],
            ["Failed ingestions (handled gracefully)", String(summary.totals.failed_ingestions)],
          ],
          [5800, 4000],
        ),
        H2("6.2 Matches by stage"),
        dataTable(
          ["Stage", "Count", "Interpretation"],
          Object.entries(summary.matches_by_stage).map(([k, v]) => [
            k, String(v),
            k === "EXACT" ? "Clean straight-through matches" :
            k === "REF_TOLERANT" ? "Same reference, minor amount/date variance absorbed" :
            "No common reference; resolved unambiguously on amount+date+rail",
          ]),
          [2600, 1600, 5600],
        ),
        H2("6.3 Exceptions by type"),
        dataTable(
          ["Exception type", "Count"],
          Object.entries(summary.exceptions_by_type).map(([k, v]) => [k, String(v)]),
          [5800, 4000],
        ),
        P("Full line-level detail for every matched pair and every exception is provided in the accompanying outputs/matched_transactions.csv and outputs/exceptions_report.csv files, including the specific reason and suggested action generated for each break \u2014 for example, an RTGS entry where the bank reported \u20B9150,000 against a ledger entry of \u20B9152,500 (outside the configured \u20B9100 RTGS tolerance) was correctly left unmatched on both sides rather than auto-linked, and a repeated NEFT reference on the AXIS feed was correctly flagged as a duplicate-suspect rather than silently matched once and ignored the second time."),

        H1("7. Alignment with Industry Best Practices"),
        Bullet("Canonical data model / schema-on-read: matching logic is decoupled from source format, the same pattern used by enterprise ETL and reconciliation platforms (e.g. canonical payment message models in ISO 20022 migrations)."),
        Bullet("Decimal-safe monetary arithmetic: no floating point is used anywhere in amount handling, per standard financial-systems practice."),
        Bullet("Idempotent, replayable ingestion: stable content-based hashing rather than random IDs, so pipeline retries are safe \u2014 a standard requirement for financial data pipelines operating at volume."),
        Bullet("Fail-soft ingestion with structured error capture: one bad file does not block a batch; failures are queryable, not just logged to stdout."),
        Bullet("No silent auto-resolution of ambiguity: matching stages are ordered strict-to-loose and stop rather than guess, consistent with control expectations in a settlement/finance context where a false match is a control failure."),
        Bullet("Exception triage with priority and ownership: mirrors real operations-queue design (severity, SLA-aging, named queue) rather than a flat diff output."),
        Bullet("Config-over-code onboarding: new bank CSV feeds are onboarded via declarative column-mapping profiles, reducing time-to-onboard and code-review surface area for each new source."),
        Bullet("Separation of concerns / testability: parsers, matcher, and exception classifier are independent modules with no shared mutable state, each covered by unit tests."),

        H1("8. Testing"),
        P("Ten unit tests (tests/test_pipeline.py) cover the core algorithmic guarantees: exact matching, tolerance-window matching, exceeding-tolerance fallthrough, unambiguous fuzzy matching, deliberate non-matching of ambiguous fuzzy candidates, bank-only/ledger-only classification, duplicate-suspect detection, staleness escalation, high-value priority escalation, and record-hash stability for dedup. All ten pass against the current implementation."),
        Code("$ python3 tests/test_pipeline.py\nPASS: test_exact_match\nPASS: test_ref_tolerant_within_tolerance\nPASS: test_ref_outside_tolerance_becomes_exception\nPASS: test_fuzzy_single_candidate_matches\nPASS: test_fuzzy_ambiguous_candidates_not_matched\nPASS: test_exception_classification_bank_only_and_ledger_only\nPASS: test_duplicate_suspect_detection\nPASS: test_stale_exception_after_threshold\nPASS: test_high_value_forces_high_priority\nPASS: test_record_hash_dedup_is_stable\n\n10 passed, 0 failed"),

        H1("9. Scaling to High-Volume Production"),
        P("The pipeline logic is deliberately written as pure, side-effect-free functions over in-memory lists for clarity and testability in this report. The same functions map directly onto a horizontally scaled deployment without algorithmic changes:"),
        dataTable(
          ["Stage", "Scale-out approach"],
          [
            ["Ingestion / normalisation", "Embarrassingly parallel per source file; run as Spark/Flink map stage or per-file worker tasks"],
            ["Stage 1/2 matching (keyed)", "Partition both sides by (bank_code, rail, txn_ref) hash \u2014 a keyed shuffle \u2014 so each partition matches independently"],
            ["Stage 3 fuzzy matching", "Partition by (bank_code, rail, value_date) window; bounded candidate sets per partition keep this tractable at volume"],
            ["Exception queue", "Publish classified exceptions to a message queue (e.g. Kafka) feeding a ticketing/ops-dashboard consumer, rather than a batch file"],
            ["Idempotency at scale", "record_hash-based dedup extends naturally to a dedup store (e.g. a keyed table) shared across distributed workers"],
          ],
          [2600, 7200],
        ),

        H1("10. Limitations & Recommended Next Steps"),
        Bullet("Rail inference from free-text narrative (MT940 :86:, CAMT Ustrd) is pattern-based; a production deployment should prefer structured scheme/purpose codes where the source bank provides them, falling back to text inference only when necessary."),
        Bullet("Amount tolerance and date-window are currently global per pipeline run; production tuning should set these per rail (e.g. tighter for RTGS, looser for NEFT) rather than one global setting."),
        Bullet("CSV bank-profile mapping is presently in-code configuration; for frequent bank onboarding, this should move to an externally editable config store with validation, so new banks can be onboarded without a code deployment."),
        Bullet("Multi-currency / FX-adjusted reconciliation (comparing settled amount against expected amount at a booked FX rate) is out of scope here and would need an FX-rate-aware tolerance stage."),
        Bullet("This report's demo run is a single-batch, single-day reconciliation; a production scheduler would run this per settlement cycle per bank, with rollover of unresolved exceptions into the next run's staleness ageing \u2014 the STALE category is already designed for that continuity."),

        H1("11. Deliverables"),
        P("All code, simulated data, generated reports, and this document are provided as a single package:"),
        Bullet("src/ \u2014 normalisation schema, four parsers, matching engine, exception handler, pipeline orchestrator"),
        Bullet("data/generate_sample_data.py \u2014 simulated multi-bank dataset generator"),
        Bullet("tests/test_pipeline.py \u2014 unit test suite (10/10 passing)"),
        Bullet("run_demo.py \u2014 end-to-end runnable demo"),
        Bullet("outputs/ \u2014 matched_transactions.csv, exceptions_report.csv, failed_ingestions.csv, reconciliation_summary.json"),
        Bullet("README.md \u2014 structure and run instructions"),
      ],
    },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync("Reconciliation_Engine_Design_Report.docx", buf);
  console.log("Report written.");
});
