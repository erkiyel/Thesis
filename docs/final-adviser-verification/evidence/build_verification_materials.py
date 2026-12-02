from __future__ import annotations

import csv
import json
import shutil
import subprocess
import zipfile
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "final-adviser-verification"
EVIDENCE = OUT / "evidence"
OLD_EVIDENCE = ROOT / "docs" / "final-defense-revisions" / "evidence"
APP_E = ROOT / "docs" / "appendix-e" / "evidence"
SRC = ROOT / "Backend" / "python"
MANUSCRIPT = Path(r"C:\Users\Erkiyel\Downloads\(THESCS2) IAC2 Group 4 - Manuscript (4).pdf")
SOURCE_SHA = "6336ba94ac4cc549161f4dfafe8ecbd28b6f6080"
WORKBOOK_SHA = "b6999879c2afac6e43d19ed68e2cf59baaba2ff22269c12df34a59161745876d"
REPORT_DATE = "2 December 2026"


def shade(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=70, start=75, bottom=70, end=75) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    margins = tc_pr.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tc_pr.append(margins)
    for name, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{name}"))
        if node is None:
            node = OxmlElement(f"w:{name}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    tr_pr.append(repeat)


def page_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, text, end])


def new_doc(title: str, subtitle: str = "") -> Document:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.72)
    section.bottom_margin = Inches(0.72)
    section.left_margin = Inches(0.78)
    section.right_margin = Inches(0.78)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(25, 31, 39)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.08
    for style_name, size in (("Title", 18), ("Heading 1", 14), ("Heading 2", 12), ("Heading 3", 10.5)):
        style = styles[style_name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.bold = style_name != "Title"
        style.font.color.rgb = RGBColor(19, 45, 66)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.space_before = Pt(9 if style_name != "Title" else 0)
        style.paragraph_format.space_after = Pt(5)
    t = doc.add_paragraph(style="Title")
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.add_run(title)
    if subtitle:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(subtitle)
        r.italic = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor(85, 99, 111)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run(f"JacDASH Asia Corp. | {REPORT_DATE} | Local evidence review")
    r.font.name = "Times New Roman"
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(85, 99, 111)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("Technical verification copy, not the thesis manuscript | Page ")
    page_field(footer)
    return doc


def para(doc, text: str, bold_prefix: str | None = None):
    p = doc.add_paragraph()
    if bold_prefix and text.startswith(bold_prefix):
        p.add_run(bold_prefix).bold = True
        p.add_run(text[len(bold_prefix):])
    else:
        p.add_run(text)
    return p


def bullet(doc, text: str, level: int = 0):
    style = "List Bullet" if level == 0 else "List Bullet 2"
    p = doc.add_paragraph(style=style)
    p.add_run(text)
    return p


def table(doc, headers: list[str], rows: list[list[object]], widths: list[float] | None = None, font_size: float = 8.2):
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    t.autofit = False
    header = t.rows[0]
    repeat_header(header)
    for i, label in enumerate(headers):
        cell = header.cells[i]
        cell.text = str(label)
        shade(cell, "1F4E68")
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_margins(cell)
        for p in cell.paragraphs:
            p.paragraph_format.space_after = Pt(0)
            for r in p.runs:
                r.font.name = "Times New Roman"
                r.font.size = Pt(font_size)
                r.font.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)
    for ridx, row in enumerate(rows):
        cells = t.add_row().cells
        tr_pr = t.rows[-1]._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        tr_pr.append(cant)
        for i, value in enumerate(row):
            cell = cells[i]
            cell.text = "" if value is None else str(value)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            set_cell_margins(cell)
            if ridx % 2:
                shade(cell, "F0F4F6")
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                for r in p.runs:
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(font_size)
                    r.font.color.rgb = RGBColor(25, 31, 39)
    if widths:
        for row in t.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Inches(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return t


def save(doc: Document, name: str) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)


def add_sources(doc, lines: list[str]):
    doc.add_heading("Evidence sources and scope", level=1)
    for line in lines:
        bullet(doc, line)


def manuscript_matrix_doc() -> None:
    doc = new_doc("Final Adviser Compliance Matrix", "Seven workstreams, verified evidence, limitations, and required actions")
    doc.add_heading("Overall result", level=1)
    para(doc, "The technical review and local regression suite are complete for source commit 6336ba94ac4cc549161f4dfafe8ecbd28b6f6080. The new same-transaction JAC-IT07 integration was not executed because the repository contains only one configured Supabase target and no isolated staging or local database. No production database write was attempted. Existing application code, database schema, source data, deployment, and thesis manuscript were not changed.")
    para(doc, "The five December 2 manual retest records and screenshot exhibits are present inside the supplied 313-page manuscript. Their user-visible outcomes can be reviewed, with explicit scope limits. The Appendix F reviewer sign-off is dated December 1, before those December 2 records, so that sign-off cannot certify the later retests.")
    rows = [
        ["1. Forecasting", "VERIFIED", "Existing corrected evaluation, fold features, prediction/error files, diagnostic JSON, and a local legacy one-row reconstruction.", "One-row reconstruction uses current XGBoost 3.4.1; it is not proof of the earlier deployed binary. Sparse/gapped series; only one 3-month fixed-origin fold.", "Use the supplied reproducibility ZIP and qualify May-July versus seven-observation results."],
        ["2. JAC-IT07", "NOT VERIFIED", "Workbook-only baseline is verified: 222 included rows, 19 observed months, PHP 12,425,321.50.", "No test/staging Supabase project or isolated PHP env. The only Backend/.env targets the existing Supabase project.", "Provide an isolated staging project and authorized test identities, then execute the 15-stage trace."],
        ["3. Deploy revisions", "PARTIALLY VERIFIED", "Manuscript embeds Cloudflare production screenshots from Nov 28 showing main at 6336ba9; local HEAD is the matching full SHA.", "No current live version response, raw Cloudflare build log, Render deployment log, or deployed Python source hash. Current workstation DNS could not resolve either host.", "Obtain Render deploy record and full frontend build artifact/log; compare to final commit and Python file hash."],
        ["4. Manual retests", "PARTIALLY VERIFIED", "Five test-specific results and 15 embedded screenshots appear in Appendix D, PDF pages 240-262.", "Tester/date are manuscript-attributed; raw screenshot originals/metadata are unavailable. TC07.2 used the revised Processing criterion. TC12.6 exercised a reused link, not time-expiry.", "Preserve initial 78-case result; annotate the verified variant and reissue reviewer sign-off after Dec 2."],
        ["5. Automated tests", "VERIFIED for Dec 2 local rerun", "25 Python, 21 frontend, 14 PHP assertions, PHP lint, Python syntax, TypeScript, and Vite build passed at the current HEAD.", "Nov 28 historical test details are partly manuscript-screenshot evidence. Six integrations are not automated tests; JAC-IT07 remains unrun.", "Use the current rerun log and source files; correct old toolchain version notes."],
        ["6. FR-01/06/07/09", "PARTIALLY VERIFIED", "Implementation fields and report flows inspected; manuscript documents known gaps; Appendix G acknowledgment is embedded.", "Structured category and brand fields are absent; consolidated collections reports are not present. Signer authority and original acknowledgment file were not independently verified.", "Maintain manual ledgers/product catalogue; obtain official product data and stakeholder scope confirmation before development."],
        ["7. Manuscript QA", "VERIFIED review; revisions pending", "Tables 5, 6, 7, 9; Appendices D-G; chronology and copy-ready corrections reviewed against the PDF.", "Table 9 prose is stale; Dec 1 sign-off predates Dec 2 retests; PDF pages 307 and 311 contain insertion placeholders/instructions; contents pagination is stale.", "Apply the copy-ready corrections personally, remove placeholders, refresh fields, and get reviewer/university confirmation."],
    ]
    doc.add_heading("Seven workstreams", level=1)
    table(doc, ["Workstream", "Status", "What evidence supports it", "Limit / blocker", "Next action"], rows, [0.78, 0.78, 1.5, 1.55, 1.45], 7.5)
    doc.add_heading("Defects found and fixed", level=1)
    para(doc, "No new application source defect was established in this verification, so no application files were changed. Previously corrected password recovery and order-status behavior are supported by the December 2 manuscript exhibits within their documented scope. The remaining defects found are evidence and manuscript defects: an impossible reviewer/retest chronology, stale retest and automated-test prose, an outdated Vite version in the manuscript, and unresolved Supabase screenshot placeholders. Proposed replacement text is in MANUSCRIPT_COPY_PASTE_REVISIONS.docx.")
    doc.add_heading("Preserved testing baseline", level=1)
    para(doc, "The original November 23, 2026 functional results remain 78 total, 73 passed, 2 failed, and 3 blocked. The five later targeted retests are supplementary and are not represented as a rerun of all 78 cases. No new production records were written and nothing was pushed or deployed.")
    doc.add_heading("Ethics and stakeholder actions", level=1)
    para(doc, "The manuscript says UB Research Ethics Committee review requested minor revisions on October 28, 2026 and explicitly says final clearance is not established (PDF pages 73-74 and 79). Only the authorized university body can determine applicable approval or corrective action; this report does not claim approval. The signed acknowledgment is preserved in Appendix G; obtain and retain the original signed file and supporting product-catalogue or stakeholder records without replacing or altering the acknowledgment.")
    add_sources(doc, [
        "Local source checkout: main, commit 6336ba94ac4cc549161f4dfafe8ecbd28b6f6080; origin/main points to the same commit. No tracked application source change was made.",
        "Manuscript: (THESCS2) IAC2 Group 4 - Manuscript (4).pdf, 313 pages, user-supplied local file. All page references in this package mean PDF page numbers.",
        "Current-run log: evidence/test-rerun-2026-12-02.log. Forecast outputs: evidence/FORECASTING_REPRODUCIBILITY_EVIDENCE.zip.",
        "Adviser comments were supplied as seven workstreams in the request; no separate verbatim comment sheet was available for line-by-line quotation.",
    ])
    save(doc, "FINAL_ADVISER_COMPLIANCE_MATRIX.docx")


IT_STAGES = [
    ("JAC-IT07-S01", "Record the existing monthly revenue total and contributing source records.", "The cleaned source workbook contains 222 included transaction rows; its 19 observed monthly totals reconcile exactly to PHP 12,425,321.50. No database month total was read. Evidence: privacy-safe monthly CSV and workbook SHA-256 " + WORKBOOK_SHA + ".", "VERIFIED for workbook baseline only; not a live database baseline."),
    ("JAC-IT07-S02", "Create one authorized test order in an isolated test environment.", "No test order was created. Only one Backend/.env exists and it is configured for the existing Supabase project; no staging/local Supabase or test environment file was found.", "NOT VERIFIED; safe staging blocker."),
    ("JAC-IT07-S03", "Record the required payment and delivered statuses for that same test order.", "Not executed because S02 was blocked. No production order/payment status was changed.", "NOT VERIFIED."),
    ("JAC-IT07-S04", "Confirm the same transaction qualifies as revenue only after both required statuses.", "Static code review shows PHP first selects delivered orders and filters via paidAndDeliveredOrders using payment status before returning order total_amount. No runtime transaction was available.", "PARTIALLY VERIFIED by source inspection only."),
    ("JAC-IT07-S05", "Compare the target month before and after; increase equals eligible order amount.", "No target period/order was created, so no before/after database revenue comparison exists.", "NOT VERIFIED."),
    ("JAC-IT07-S06", "Reload/reprocess and confirm the same order is counted once.", "Not run. No saved test transaction exists to replay.", "NOT VERIFIED."),
    ("JAC-IT07-S07", "Confirm system sales do not duplicate the imported historical source.", "Python code excludes system revenue for months that overlap imported revenue and reports the exclusion; this was not tested against database rows.", "PARTIALLY VERIFIED by source inspection only."),
    ("JAC-IT07-S08", "Confirm re-import/reload does not duplicate imported historical records.", "PHP code checks source SHA-256 and uploader before inserting; workbook audit excluded two possible duplicate candidates. No live import or unique-constraint behavior was exercised.", "PARTIALLY VERIFIED by source and workbook review only."),
    ("JAC-IT07-S09", "Generate a fresh three-month forecast from the post-transaction dataset.", "No forecast was generated from a test order. Historical workbook forecasts are separate and are not substituted as JAC-IT07 evidence.", "NOT VERIFIED."),
    ("JAC-IT07-S10", "Trace exact revenue input from PHP to Python.", "PHP source passes the selected import records plus completedSystemRevenue() to runForecastEngine(); Python action is revenue_forecast. No request/process trace was captured.", "PARTIALLY VERIFIED by static code trace only."),
    ("JAC-IT07-S11", "Verify actual predictions/errors from that exact input and transaction.", "No JAC-IT07 forecast exists; no transaction-linked prediction can be reported.", "NOT VERIFIED."),
    ("JAC-IT07-S12", "Verify the new forecast_runs and forecast_results persistence.", "No Supabase writes or reads were attempted for this test.", "NOT VERIFIED."),
    ("JAC-IT07-S13", "Retrieve the new run from Supabase through the application API.", "No new run identifier exists to retrieve.", "NOT VERIFIED."),
    ("JAC-IT07-S14", "Refresh dashboard and confirm the new run remains visible.", "Earlier saved forecast history was visible in the Dec 1 evidence package, but it is not the new JAC-IT07 run.", "NOT VERIFIED for JAC-IT07."),
    ("JAC-IT07-S15", "Confirm the AI warning on the same refreshed forecast result.", "The dashboard warning was captured in the prior Dec 1 dashboard screenshot; it was not linked to a new JAC-IT07 run.", "PARTIALLY VERIFIED as an existing UI element; NOT VERIFIED for JAC-IT07."),
]


def make_it07_evidence() -> None:
    pkg = EVIDENCE / "jac-it07"
    pkg.mkdir(parents=True, exist_ok=True)
    csv_path = pkg / "stage_matrix.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["test_id", "expected_result", "actual_observation", "status", "date", "environment", "source_records_or_evidence", "blocker"])
        for sid, expected, actual, status in IT_STAGES:
            blocker = "No isolated staging/local Supabase target; test writes were not attempted." if "NOT VERIFIED" in status or "PARTIALLY VERIFIED" in status else ""
            writer.writerow([sid, expected, actual, status, REPORT_DATE, "Local source review; no staging application/database session", "Clean workbook SHA-256 " + WORKBOOK_SHA if sid.endswith("S01") else "Source references stated in integration report", blocker])
    (pkg / "baseline_monthly_revenue.csv").write_bytes((OLD_EVIDENCE / "monthly_revenue_privacy_safe.csv").read_bytes())
    (pkg / "blocker_record.md").write_text(
        "# JAC-IT07 execution blocker\n\n"
        "Status: NOT VERIFIED as an end-to-end integration test. On 2 December 2026, the workspace contained a single Backend/.env configured for the existing Supabase project and no .env.staging, .env.test, local Supabase configuration, Docker Compose database, or separate staging service configuration. The existing project is treated as production because its environment cannot be proven isolated. No authenticated request, order creation, payment/status update, import, forecast-run insert, forecast-results insert, or other database write was attempted.\n\n"
        "Required to resume safely: provide an isolated staging Supabase project with its own non-production credentials and test users, plus a staging backend/frontend or a documented local Supabase environment. Confirm that the staging database uses the approved schema. Then execute each stage with a unique test order ID and retain redacted application/API/database evidence.\n\n"
        "This file is a blocker record, not an execution log. No screenshot or transaction trace is fabricated.\n", encoding="utf-8")
    (pkg / "php-python-static-trace.md").write_text(
        "# Static PHP-to-Python route reviewed for JAC-IT07\n\n"
        "- Backend/php/index.php: completedSystemRevenue() selects delivered orders, reads payment_status, filters with paidAndDeliveredOrders(), and emits order total_amount using order created_at.\n"
        "- Backend/php/index.php: POST /admin/forecasts/run loads only the import owned by the current manager/admin, calls completedSystemRevenue(), and sends records plus systemRevenue into runForecastEngine().\n"
        "- Backend/php/index.php: runForecastEngine() invokes the configured Python script through the existing process runner.\n"
        "- Backend/python/revenue_forecast.py: forecast() aggregates imported/system revenue by month. When a month overlaps, it excludes the system aggregate for that month and prefers the imported monthly report to avoid double-counting.\n"
        "- PHP then inserts forecast_runs and forecast_results; GET /admin/forecasts returns stored results. This was source inspection only, not a live JAC-IT07 execution.\n\n"
        "Relevant source locations at commit " + SOURCE_SHA + ": Backend/php/index.php around lines 517, 582, 914, 960; Backend/python/revenue_forecast.py around lines 554-575.\n", encoding="utf-8")
    (pkg / "README.md").write_text(
        "# JAC-IT07 evidence package\n\n"
        "This package records the workbook-only baseline and the stage-by-stage verification status. JAC-IT07 was not executed end to end because no isolated staging Supabase environment was available. The configured backend environment was not used. No test transaction was created and no production database changes were made.\n\n"
        "Contents: stage_matrix.csv, baseline_monthly_revenue.csv (aggregate-only), php-python-static-trace.md, and blocker_record.md. The baseline CSV contains no customer, invoice, PO, SI, or DR identifiers. The cleaned workbook itself is not included.\n\n"
        "The baseline describes the authorized cleaned workbook, not current Supabase totals. It contains 222 included transactions, 19 observed months, and PHP 12,425,321.50 reconciled revenue. It must not be presented as the before-total for a live system order.\n", encoding="utf-8")
    zip_path = OUT / "JAC-IT07_EXECUTION_EVIDENCE.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(pkg.iterdir()):
            z.write(path, f"JAC-IT07/{path.name}")


def integration_doc() -> None:
    doc = new_doc("JAC-IT07 End-to-End Integration Report", "A single transaction-to-revenue-to-forecast trace, with explicit execution status")
    doc.add_heading("Executive result", level=1)
    para(doc, "JAC-IT07 is NOT VERIFIED end to end. The local cleaned workbook baseline was recalculated and reconciles to PHP 12,425,321.50 across 222 included transaction rows and 19 observed months, but it is not a current Supabase monthly total. A safe test order, payment update, delivery update, forecast write, forecast retrieval, and post-refresh trace were not performed.")
    para(doc, "The only backend environment file found is Backend/.env, configured to the existing Supabase project. No separate staging project or local Supabase setup was found. Since the user required a controlled test environment and forbade real-company/production changes, no write-capable PHP endpoint was called.")
    doc.add_heading("Baseline available without a database write", level=1)
    table(doc, ["Baseline source", "Included rows", "Observed months", "Revenue", "Missing periods"], [["Cleaned workbook, SHA-256 " + WORKBOOK_SHA, "222", "19, 2024-02 through 2026-08", "PHP 12,425,321.50", "2024-08 to 2024-12; 2025-01 to 2025-06; 2025-12"]], [1.7, 0.65, 1.25, 1.0, 1.55], 8)
    para(doc, "The month-by-month series and included record counts are in JAC-IT07_EXECUTION_EVIDENCE.zip. The input workbook is excluded because it contains client names and transaction references. Missing months remain unknown, not zero. No specific test-order month was selected because no isolated system was available.")
    doc.add_heading("Source flow reviewed", level=1)
    for item in [
        "Frontend: the revenue dashboard sends the selected import ID and horizon to the authenticated PHP API. The request includes the Supabase access token through the existing API client.",
        "PHP: POST /admin/forecasts/run loads the current user's import, obtains completedSystemRevenue(), and calls the existing Python runner with historical records and systemRevenue. completedSystemRevenue() first selects delivered orders and includes only orders accepted by the paid-and-delivered helper.",
        "Python: Backend/python/revenue_forecast.py aggregates monthly amounts. Where imported and system months overlap, imported monthly revenue is preferred and the system amount for that same month is excluded. Missing calendar months are not filled with zero.",
        "Persistence: PHP inserts a forecast_runs row and corresponding forecast_results rows. GET /admin/forecasts reads saved run and result rows; the UI refreshes its saved run list.",
    ]:
        bullet(doc, item)
    para(doc, "This is source inspection, not proof that a live PHP process invoked Python, that Supabase accepted writes, or that a specific transaction affected a forecast.")
    doc.add_heading("JAC-IT07 stage results", level=1)
    rows = [[sid, status, expected, actual] for sid, expected, actual, status in IT_STAGES]
    table(doc, ["Stage / test ID", "Status", "Expected", "Actual observation and evidence"], rows, [1.0, 0.75, 1.55, 3.0], 7.5)
    doc.add_heading("Existing scenarios are separate evidence", level=1)
    prior = [
        ["JAC-IT01", "Role dashboards, refresh/session and restricted navigation", "PARTIALLY VERIFIED", "Manuscript Appendix F pages 301-306 describes browser observations and includes stills. Direct server-side API authorization and source video files were not independently supplied."],
        ["JAC-IT02", "Add medicine then display it in client catalogue", "PARTIALLY VERIFIED", "Manuscript says Nebivolol was added and shown. The original database screenshots and independent post-refresh proof were not available."],
        ["JAC-IT03", "Client order visible to admin and after refresh", "PARTIALLY VERIFIED", "Order EC511DA6 is described and screenshot figures are present. Underlying orders/order_items evidence is not fully available for independent inspection."],
        ["JAC-IT04", "Status/tracking update appears in client tracking", "PARTIALLY VERIFIED", "Screenshots show Processing and Storehouse. order_tracking_events database row was not independently inspected."],
        ["JAC-IT05", "Paid plus delivered order appears in purchase history", "PARTIALLY VERIFIED", "The browser result is documented, but the provided manuscript says payment/database evidence is team-held and not independently available."],
        ["JAC-IT06", "Existing source produces a three-month run", "PARTIALLY VERIFIED", "Saved-run/dashboard evidence and historical metrics are documented. It is a separate demonstration and does not trace a same test order through revenue, PHP, Python, Supabase persistence, and refresh."],
        ["JAC-IT07", "Same test order contributes once to revenue and to a newly persisted forecast", "NOT VERIFIED", "No isolated environment or transaction-linked evidence; this is the new required connected test."],
    ]
    table(doc, ["ID", "Workflow", "Status", "Evidence qualification"], prior, [0.75, 1.65, 0.85, 3.05], 7.5)
    doc.add_heading("Conditions to execute JAC-IT07", level=1)
    for item in [
        "Provide a non-production Supabase project with an isolated schema/seed and test manager/client accounts. Confirm it has the same approved constraints without pointing to the production project.",
        "Select a target month and record its starting system revenue using source row IDs in a restricted log. Do not attach unrelated client records to the thesis copy.",
        "Create exactly one authorized test order, capture its order ID, line items, total, and creation date; update payment and order to paid and delivered under the supported workflow.",
        "Capture before/after monthly source rows and prove delta = the test order total. Reload and repeat aggregation to prove the delta is not doubled. Verify overlapping imported months use the imported source once.",
        "Capture the exact HTTP request/response and a sanitized PHP-to-Python invocation log; save forecast_runs and forecast_results row identifiers in staging, then retrieve with GET /admin/forecasts and refresh the browser.",
        "Capture the AI warning in the same new run view. Record tester, date/time/timezone, source commit, frontend build ID, Render release, Python version, and test data provenance.",
    ]:
        bullet(doc, item)
    para(doc, "The above is a safe execution procedure, not a record of an executed test. No stage beyond the workbook-only baseline is reported as end-to-end passed.")
    add_sources(doc, [
        "Source: Backend/php/index.php, completedSystemRevenue(), runForecastEngine(), POST /admin/forecasts/run, and GET /admin/forecasts.",
        "Source: Backend/python/revenue_forecast.py, forecast() and imported/system overlap handling.",
        "Baseline: cleaned workbook SHA-256 " + WORKBOOK_SHA + "; aggregate-only data in the evidence ZIP.",
        "Previous integration scenario descriptions/screenshots: user-supplied manuscript PDF pages 301-311. They are not substituted for JAC-IT07.",
    ])
    save(doc, "JAC-IT07_END_TO_END_INTEGRATION_REPORT.docx")


def retest_doc() -> None:
    doc = new_doc("Functional Retest Verification", "Five targeted retests, preserved initial results, and screenshot-based scope")
    doc.add_heading("Summary", level=1)
    para(doc, "The supplied manuscript preserves the original November 23 result of 78 total cases, 73 passed, 2 failed, and 3 blocked. It separately documents five December 2 retest scenarios and embeds case-specific screenshots on PDF pages 248-262. Those screenshots show the reported interface outcomes. This is a bounded review of those documented scenarios; it is not a new live execution by this reviewer and does not establish a single fully revision-identified deployment.")
    table(doc, ["Case", "Original outcome", "Manuscript retest outcome", "Independent evidence review"], [
        ["JAC-TC07.2", "Failed", "Passed, Pending to Processing", "VERIFIED for the revised Pending-to-Processing browser workflow and displayed refresh persistence. The original Pending-to-Confirmed transition was not retested; confirm the revised criterion with stakeholders."],
        ["JAC-TC12.2", "Failed", "Passed", "VERIFIED for the shown deployed reset path. D-R08 to D-R09 show the reset email and accessible form; D-R12 shows jacdash.pages.dev/reset-password. Exact backend revision is not established."],
        ["JAC-TC12.3", "Blocked", "Passed", "VERIFIED within documented scope: D-R09 to D-R11 show reset form, success notice, and Manager workspace after sign-in with the new password. The password itself is masked/not disclosed."],
        ["JAC-TC12.5", "Blocked", "Passed", "VERIFIED within documented scope: D-R13 shows mismatch rejection; D-R14 to D-R15 show sign-in with existing credentials and Manager workspace."],
        ["JAC-TC12.6", "Blocked", "Passed", "PARTIALLY VERIFIED: D-R07/D-R12 show rejection and recovery guidance for a previously reused link. Elapsed-time expiry was not separately tested."],
    ], [0.8, 0.8, 1.05, 3.65], 7.7)
    para(doc, "The status labels above describe the evidence available in the manuscript. They do not override the source manuscript or prove production backend/Python source revision. Preserve the original failure/block results as historical results; report these five targeted retests separately.")
    doc.add_heading("Case-level record", level=1)
    cases = [
        ("JAC-TC07.2 - Save processing/delivery status", "Initial: Failed, Nov 23. Retest: Dec 2. Role: Administrator and Partnership Account. Tester attribution in manuscript: Fiona; a later sign-off names Fiona Marie Passi, but the sign-off date is before the retest.", "Expected: save a supported status and tracking event, show it in both permitted views, and retain after refresh. Observed: order 18685FEE moves Pending to Processing; screenshots show Processing/Storehouse in admin and client view before and after refresh. Evidence: D-R01-D-R05, PDF 248-252.", "Passed only for revised Pending-to-Processing criterion. The original Confirmed status was unsupported and was not retested. Formal stakeholder/requirements alignment remains open."),
        ("JAC-TC12.2 - Password reset redirect URL", "Initial: Failed, Nov 23. Retest: Dec 2. Role: Manager. Tester attributed as Fiona in the retest record.", "Expected: reset email opens the deployed JacDASH reset page. Observed: reset email and usable reset form are shown, and browser address shows jacdash.pages.dev/reset-password. Evidence: D-R08, D-R09, D-R12-D-R13, PDF 255-260.", "Pass within shown redirect/form scope. The screenshot set has no independently captured raw email headers or backend release identifier."),
        ("JAC-TC12.3 - Complete reset and log in with new password", "Initial: Blocked, Nov 23. Retest: Dec 2. Role: Manager. Password is not included in evidence.", "Expected: password update succeeds and new credentials authenticate. Observed: success message appears and a Manager workspace is shown after the reported new-password login. Evidence: D-R08-D-R11, PDF 255-258.", "Pass within browser evidence scope; do not disclose or reproduce credentials."),
        ("JAC-TC12.5 - Mismatched passwords", "Initial: Blocked, Nov 23. Retest: Dec 2. Role: Manager.", "Expected: mismatch is rejected without updating the password. Observed: explicit mismatch error, then sign-in with existing credentials reaches Manager workspace. Evidence: D-R13-D-R15, PDF 260-262.", "Pass within the documented sequence; the screenshots show masked password values only."),
        ("JAC-TC12.6 - Expired or reused reset link", "Initial: Blocked, Nov 23. Retest: Dec 2. Role: Manager.", "Expected: invalid token cannot change password and the recovery route is available. Observed: reused link displays invalid/expired message and offers a new reset link. Evidence: D-R06-D-R07 and D-R12, PDF 253-254 and 259.", "Reused-link variant verified. An elapsed-time-expired token was not separately exercised. Keep this qualification in Table 6 and the narrative."),
    ]
    for title, record, observed, limitation in cases:
        doc.add_heading(title, level=2)
        para(doc, record)
        para(doc, observed)
        para(doc, "Scope note: " + limitation, "Scope note:")
    doc.add_heading("Attribution and chronology exception", level=1)
    para(doc, "The retest pages state the deployed frontend and identify Fiona as tester (PDF page 240); the sign-off on page 309 names Fiona Marie Passi and reviewer Ilene Dayle Aquino, dated December 1, 2026. Because that sign-off predates the December 2 retests, it cannot serve as reviewer approval of them. The identities are manuscript-attributed, not independently authenticated by original media metadata. Ask the actual reviewer to issue a correctly dated review after examining the December 2 exhibits; do not alter the original signature.")
    doc.add_heading("Historical totals", level=1)
    para(doc, "Keep Table 5 as 78 initial cases: 73 passed, 2 failed, 3 blocked. Table 6 may report the five targeted scenarios separately with the scope notes above. Do not change the original totals or claim 78 were re-executed on one identified final deployment.")
    add_sources(doc, [
        "User-supplied 313-page manuscript, Appendix D PDF pages 219-246; retest figures D-R01-D-R15 are embedded on PDF pages 248-262.",
        "This report did not use the admin credentials, reset links, Supabase, or production database. Screenshots were visually inspected in the supplied PDF; original separate image files and video metadata were not supplied.",
    ])
    save(doc, "FUNCTIONAL_RETEST_VERIFICATION.docx")


def automated_doc() -> None:
    doc = new_doc("Automated Testing Verification", "Historical runs distinguished from a fresh local run on the final source checkout")
    doc.add_heading("Source revision and environment", level=1)
    table(doc, ["Field", "Verified value"], [
        ["Repository revision", SOURCE_SHA + ", branch main; origin/main points to same SHA"],
        ["Working tree", "No tracked application-source edits; generated evidence is untracked under docs."],
        ["Current local runtimes", "Windows; Python 3.14.0; NumPy 2.5.3; XGBoost 3.4.1; openpyxl 3.1.5; Node v24.12.0; npm 11.6.2; Vite 7.3.6; PHP 8.2.12."],
        ["Run date", "2 December 2026, Asia/Manila"],
    ], [1.5, 4.7], 8.3)
    doc.add_heading("Result matrix", level=1)
    table(doc, ["Activity", "Command / source", "Result", "Status / limitation"], [
        ["Nov 28 Python revenue tests", "Python unittest, test_revenue_forecast.py; shown in manuscript Appendix F, PDF pp. 293-296", "10 tests; screenshot shows 10 tests and OK. Method names match current script.", "PARTIALLY VERIFIED historically: no original raw log or hash-bound test output was supplied; version/date are manuscript-reported."],
        ["Dec 1 Python suites", "..\\.venv\\Scripts\\python.exe -m unittest -v test_revenue_forecast test_forecast; evidence/python-tests-2026-12-01.log", "25 passed: 10 revenue tests plus 15 medicine-quantity tests.", "VERIFIED by saved execution log; current source HEAD is the same SHA."],
        ["Dec 2 Python suites", "Same unittest command, run from Backend/python", "25 passed, 0 failed; 10 + 15 test split retained.", "VERIFIED; fresh rerun on current HEAD."],
        ["Frontend unit tests", "Frontend: npm run test:unit (Node built-in node:test)", "21 passed, 0 failed.", "VERIFIED on Dec 2 current HEAD."],
        ["PHP order status", "C:\\xampp\\php\\php.exe Backend/php/tests/order-status.test.php", "14 assertions passed.", "VERIFIED on Dec 2 current HEAD."],
        ["PHP syntax", "php -l on index.php, forecast-sales.php, order-status.php, order-status.test.php", "4/4 no syntax errors.", "VERIFIED on Dec 2."],
        ["Python syntax", "Backend .venv python -m py_compile on revenue_forecast.py, forecast.py, sales_report.py, and both Python test files", "Exit 0.", "VERIFIED on Dec 2."],
        ["TypeScript", "Frontend npm run typecheck", "tsc --noEmit; exit 0.", "VERIFIED on Dec 2."],
        ["Vite production build", "Frontend npm run build", "Build passed, Vite 7.3.6; a minified JS chunk exceeds 500 kB advisory.", "VERIFIED locally; not a deployment check."],
        ["Six existing integration scenarios", "Manuscript Appendix F, PDF pp. 301-306", "Six separate browser workflow demonstrations are documented.", "PARTIALLY VERIFIED; see integration report. They are not automated tests or the connected JAC-IT07 trace."],
        ["JAC-IT07", "New connected order-to-forecast procedure", "No test order or new run exists.", "NOT VERIFIED; isolated staging environment unavailable."],
    ], [1.15, 1.65, 1.55, 1.85], 7.5)
    doc.add_heading("Historical run details", level=1)
    para(doc, "The November 28 manuscript screenshot shows ten named revenue test methods and 'Ran 10 tests ... OK'. The manuscript describes Python 3.15.2, but the screenshot itself does not show interpreter version, command, commit, or timestamp; that context is attributed to Appendix F, not independently verified from the original terminal log. The present local virtual environment is Python 3.14.0. These are distinct environments and should not be silently merged.")
    para(doc, "The December 1 saved log records 25 Python tests and the full method output. The fresh December 2 log reruns the two Python modules, frontend tests, typecheck/build, Python syntax, PHP lint, and PHP order-status assertions on commit " + SOURCE_SHA + ".")
    doc.add_heading("Version discrepancy to correct in Appendix F", level=1)
    para(doc, "The manuscript reports Vite 7.3.8 for the November 28 Cloudflare build and local build. The current checked-out Frontend/package-lock.json and installed npm dependency report Vite 7.3.6. This does not prove the deployment was built from a different source commit, but the build-tool version differs and the lockfile/build provenance must be reconciled before asserting identical build environments. Appendix F also reports Python 3.15.2 for its prior test context; current local Python is 3.14.0.")
    doc.add_heading("Test scope", level=1)
    para(doc, "Automated tests verify selected assertions in their source modules. They do not establish production authentication, account permissions, email delivery, live Supabase persistence, or end-to-end integration. No forecasting metric was altered. No fresh production forecast was run.")
    add_sources(doc, [
        "Fresh complete execution output: evidence/test-rerun-2026-12-02.log.",
        "Historical Dec 1 logs: docs/final-defense-revisions/evidence/python-tests-2026-12-01.log, frontend-unit-2026-12-01.log, typecheck-2026-12-01.log, build-2026-12-01.log, and php-checks-2026-12-01.log.",
        "Historical Nov 28 screenshot and assertions: user-supplied manuscript PDF page 296 and Backend/python/test_revenue_forecast.py at the current source revision.",
    ])
    save(doc, "AUTOMATED_TESTING_VERIFICATION.docx")


def deployment_doc() -> None:
    doc = new_doc("Deployment Revision Verification", "Cloudflare Pages, Render PHP, and the Python forecasting implementation")
    doc.add_heading("Status summary", level=1)
    table(doc, ["Component", "Status", "Evidence", "Conclusion"], [
        ["Cloudflare Pages frontend", "PARTIALLY VERIFIED", "Manuscript Appendix F PDF pp. 308-310 embeds Cloudflare screenshots dated Nov 28. Production listing shows main at short SHA 6336ba9 and success; local main/origin/main is full SHA " + SOURCE_SHA + ".", "The short SHA maps to the local full SHA in this checkout. Screenshot evidence is present, but raw Cloudflare build log and fresh live deployment verification were unavailable."],
        ["Render PHP backend", "NOT VERIFIED", "Manuscript PDF pp. 308, 311 says Render source revision evidence pending. This workstation could not resolve thesis-9pft.onrender.com for a read-only health GET.", "No Render release/commit ID, image digest, deployment log, or current backend version response was available."],
        ["Python forecasting implementation", "NOT VERIFIED", "Python forecasting code is part of this repository and the current local backend tree; no Render release artifact or deployed forecast.py hash was provided.", "Do not infer deployed Python revision from Cloudflare SHA, API success, or local source."],
    ], [1.1, 0.9, 2.15, 2.05], 7.8)
    doc.add_heading("Local revision used for current checks", level=1)
    para(doc, "git rev-parse HEAD returned " + SOURCE_SHA + ". The branch is main and origin/main points to the same revision. The Dec 2 automated rerun used this checkout. No tracked application-source changes were made during this verification.")
    doc.add_heading("Cloudflare evidence qualification", level=1)
    para(doc, "The screenshot embedded on manuscript PDF page 310 shows production service jacdash, repository erkiyel/Thesis, main branch, abbreviated commit 6336ba9, successful status, and deployment time Nov 28, 2026. The second screenshot shows the current production listing at the same abbreviated prefix. The manuscript gives the associated full SHA as " + SOURCE_SHA + " and cites a Cloudflare log filename, but the raw log is not in the project evidence folder. Local Git has a matching full SHA, so the source correspondence is strong within the supplied record; the deployed build cannot be independently queried from this workstation.")
    doc.add_heading("Current network attempt", level=1)
    para(doc, "On Dec 2, 2026, read-only GET attempts to https://jacdash.pages.dev and https://thesis-9pft.onrender.com/api/healthz failed before HTTP response with 'No such host is known' from this workstation. This is a local DNS/network reachability failure and says nothing about production health. No authenticated or write endpoint was called.")
    doc.add_heading("Render/Python evidence needed", level=1)
    for item in [
        "Export a Render deployment detail page or deploy log that identifies the production service, deploy time, commit SHA, and Docker/image digest. Preserve the unedited original in the restricted project evidence archive.",
        "If PHP and Python ship in the same Docker image, state that architecture and provide the exact image/deploy identifier; verify the deployed Backend/php/index.php and Backend/python/revenue_forecast.py hashes against the tested commit.",
        "If Python is a separate service, provide its service name, source revision or artifact digest, runtime version, and deployment log separately.",
        "After evidence is available, compare the full source/artifact revision and rerun the applicable test suite on the exact final source commit. Do not deploy during this verification.",
    ]:
        bullet(doc, item)
    doc.add_heading("Build version note", level=1)
    para(doc, "The manuscript says the Cloudflare build used Vite 7.3.8. Current Frontend lockfile and installed package are Vite 7.3.6. The deployment screenshot proves a source commit prefix, not the exact lockfile or dependency install. Record the deployment build log's actual dependency version; do not state toolchain parity until that is reconciled.")
    save(doc, "DEPLOYMENT_REVISION_VERIFICATION.docx")


def manuscript_revisions_doc() -> None:
    doc = new_doc("Manuscript Copy-Paste Revisions", "Exact PDF page targets and proposed text; the original manuscript is unchanged")
    para(doc, "Page numbers below are PDF page numbers in the supplied 313-page manuscript, not Word's logical page numbering. These edits are proposals for the authors/adviser to apply. This verification did not modify the manuscript.")
    doc.add_heading("Keep unchanged", level=1)
    bullet(doc, "PDF page 139, Table 5: preserve the initial result exactly: 78 cases, 73 passed, 2 failed, and 3 blocked.")
    bullet(doc, "Appendix D initial records on PDF pages 219-239: preserve as historical records.")
    bullet(doc, "Appendix G acknowledgment on PDF pages 312-313: preserve the signed material. Do not recreate, replace, or alter the signature.")
    doc.add_heading("1. Abstract", level=1)
    para(doc, "Target: PDF page 4. Replace any wording that implies all 78 cases were retested or all 78 passed after correction with:")
    q = doc.add_paragraph()
    q.paragraph_format.left_indent = Inches(0.28)
    q.add_run("Initial functional testing recorded 73 passed, two failed, and three blocked test cases out of 78. Five affected scenarios were subsequently retested on December 2, 2026, using the revised supported order-status transition and the documented password-recovery cases. The available evidence supports the displayed order-status update, password-reset redirect and completion, mismatch rejection, and reused-link rejection; elapsed-time expiry was not separately tested. These targeted retests did not constitute re-execution of all 78 cases.").italic = True
    doc.add_heading("2. Table 6 note and retest narrative", level=1)
    para(doc, "Targets: PDF pages 140-142 and Appendix D pages 240-246. Keep Table 6 as a separate retest table, but replace or add the note below it:")
    q = doc.add_paragraph()
    q.paragraph_format.left_indent = Inches(0.28)
    q.add_run("Note. The original November 23, 2026 outcomes remain unchanged. The December 2 retests address five selected scenarios only. JAC-TC07.2 was retested using Pending-to-Processing because Confirmed is not a supported database enum value; the original Pending-to-Confirmed transition was not retested. JAC-TC12.6 evidence demonstrates rejection of a previously reused link; a link tested after expiration by elapsed time was not separately exercised. The screenshots document browser-visible outcomes, but they do not identify the deployed Render PHP or Python source revision.").italic = True
    para(doc, "Tester attribution should read 'Fiona, as reported in the test record' unless the group verifies the original tester record. The current manuscript identifies Fiona on PDF page 240 and names Fiona Marie Passi in a reviewer sign-off on page 309; the latter sign-off is dated December 1, before the retest date. Have the actual reviewer issue a new review/sign-off dated after inspecting the December 2 evidence. Do not backdate or change the original signature.")
    doc.add_heading("3. Table 7 requirement traceability", level=1)
    para(doc, "Targets: PDF pages 143-145. Keep the failed/blocked history separate from retest status. Recommended wording for affected rows:")
    table(doc, ["Requirement/workflow", "Proposed status wording"], [
        ["Orders and Delivery Tracking / JAC-TC07", "Targeted retest passed for the supported Pending-to-Processing update and shown tracking persistence. Original Confirmed transition was not retested; stakeholder alignment with the revised operational meaning remains to be confirmed."],
        ["Forgot Password / JAC-TC12", "Targeted cases supported by Appendix D screenshots. JAC-TC12.6 demonstrates the reused-link variant; elapsed-time expiry was not separately tested. This is not a full retest of every authentication or email setting."],
        ["FR-01 Medicine classification", "Partially implemented / insufficiently verified: no structured classification field or approved category values were demonstrated."],
        ["FR-06 Sales and collection summaries", "Partially implemented: historical sales/revenue data and individual payment records exist, but a consolidated sales-and-collections report was not demonstrated."],
        ["FR-07 Operational overview", "Partially implemented: selected operational counts exist, but a consolidated orders/deliveries/collections overview was not demonstrated."],
        ["FR-09 Brand information", "Not fully verified/implemented: no structured brand attribute was demonstrated; an official product catalogue is also unavailable for validation."],
    ], [1.8, 4.45], 8.1)
    doc.add_heading("4. Table 9 and automated-test prose", level=1)
    para(doc, "Targets: PDF pages 151-153. Preserve the original manual row as the original result. Add a distinct retest row; correct the old ten-test prose to the test execution it describes.")
    q = doc.add_paragraph()
    q.paragraph_format.left_indent = Inches(0.28)
    q.add_run("Automated verification rerun on December 2, 2026, at source commit 6336ba94ac4cc549161f4dfafe8ecbd28b6f6080: 25 Python unit tests passed (10 revenue tests and 15 medicine-quantity tests); 21 frontend unit tests passed; 14 PHP order-status assertions passed; PHP lint passed for four files; Python syntax checking passed for five files; TypeScript checking passed; and the Vite production build passed with a non-failing large-chunk warning. These are local automated checks and do not replace manual retesting, production integration, or deployment revision verification.").italic = True
    q = doc.add_paragraph()
    q.paragraph_format.left_indent = Inches(0.28)
    q.add_run("The six earlier integration scenarios were separate application-level demonstrations and remain limited to the evidence stated for each scenario. They do not form a single transaction-to-forecast trace. JAC-IT07 was not executed because an isolated staging environment was unavailable; no production write was attempted.").italic = True
    para(doc, "Remove the sentence on PDF page 152 that says the password-recovery email flow, authenticated status update, and blocked cases still require retest; it predates the December 2 Appendix D evidence. Replace it with the two paragraphs above. Update PDF page 153 so it does not say all six workflows were comprehensively passed: state that the manuscript documents six separate browser scenarios, with the evidence limits enumerated in Appendix F, and that JAC-IT07 remains not verified.")
    doc.add_heading("5. Appendix D/F evidence corrections", level=1)
    para(doc, "Appendix D PDF pages 240-262 include the five case records and screenshots. Keep them, subject to the scope notes above. Table 5 remains historical; the focused outcomes must not be added to the initial counts as if a full test rerun occurred.")
    para(doc, "Appendix F PDF page 293 reports Vite 7.3.8; the current checked-out package lock and installation report Vite 7.3.6. Reconcile this against the actual Cloudflare build log and label each build environment. PDF pages 308-311 say Render/Python revision evidence is pending; retain that limitation until the actual Render deploy record and deployed Python artifact hash are obtained.")
    para(doc, "On PDF page 309, reviewer Ilene Dayle Aquino is dated December 1, 2026, but the retests in Appendix D are dated December 2. Do not use that sign-off as review of later evidence. Obtain a correctly dated, genuine reviewer record after the evidence has been reviewed.")
    doc.add_heading("6. Remove unresolved screenshot placeholders", level=1)
    para(doc, "Targets: PDF pages 307 and 311. The manuscript currently includes '[INSERT APPROVED / REDACTED SUPABASE ... SCREENSHOT]' instructions and tells the group to insert evidence. The original programmer screenshots were not supplied for independent inspection. Remove the placeholder table and replace it with:")
    q = doc.add_paragraph()
    q.paragraph_format.left_indent = Inches(0.28)
    q.add_run("The Supabase database screenshots described as team-held were not made available for independent review. Database-level assertions for the order, related order items, payment status, and tracking-event rows are therefore not independently verified in this appendix. No screenshot placeholder is retained. These items may be reported as verified only after the original approved, redacted records are inspected and the visible fields are identified.").italic = True
    para(doc, "Remove the 'INSERTION NOTE' on PDF page 311. Keep the request to avoid claiming unseen fields, but convert it to an evidence status statement rather than an instruction to add material later.")
    doc.add_heading("7. Contents, ethics, and Appendix G", level=1)
    para(doc, "Refresh the Table of Contents and other Word fields after all page edits. The front-matter contents on PDF pages 7-8 points to Appendix D at page 202, while the current rendered Appendix D begins at PDF page 219; several later additions also shift page references. Update table/figure lists and cross-references from the final DOCX, then render the final PDF.")
    para(doc, "Keep the ethics statements on PDF pages 73-74 and 79 explicit: the manuscript reports review with requested minor revisions and says final ethics clearance is not established. Obtain the University of Baguio Research Ethics Committee's official determination and applicable corrective direction. Do not infer or backdate approval.")
    para(doc, "Appendix G appears in the supplied PDF on pages 312-313. Preserve the signed acknowledgment. Obtain the original signed file, evidence of signatory authority, and any referenced stakeholder/product-catalogue correspondence from the project records; do not fabricate or replace them. The acknowledgment documents awareness of limitations, not completion of FR-01/06/07/09.")
    doc.add_heading("8. Required author actions", level=1)
    for item in [
        "Apply and check the proposed passages with the adviser; this document is not the thesis itself.",
        "Get the reviewer's genuine post-Dec 2 sign-off and confirm Fiona's actual tester identity from the original record.",
        "Remove the Supabase screenshot placeholders without inserting unsupported material; request redacted source evidence from the authorized holder if it is available.",
        "Request safe staging credentials/environment for JAC-IT07 and Render source-revision evidence.",
        "Ask the university ethics office for the actual ethics status and required actions; do not claim approval until issued.",
        "Refresh contents, page fields, table/figure lists and re-render the final manuscript after author edits.",
    ]:
        bullet(doc, item)
    add_sources(doc, [
        "Source manuscript: user-supplied (THESCS2) IAC2 Group 4 - Manuscript (4).pdf, 313 pages.",
        "Local source and tests: current Git commit " + SOURCE_SHA + "; complete test log in evidence/test-rerun-2026-12-02.log.",
        "No edits were made to the manuscript file.",
    ])
    save(doc, "MANUSCRIPT_COPY_PASTE_REVISIONS.docx")


def evidence_index_doc() -> None:
    doc = new_doc("Evidence Index", "Deliverables, provenance, status labels, and insertion guidance")
    doc.add_heading("Requested output files", level=1)
    rows = [
        ["FINAL_ADVISER_COMPLIANCE_MATRIX.docx", "Seven-workstream status, limits, action list", "Review summary; not manuscript text."],
        ["JAC-IT07_END_TO_END_INTEGRATION_REPORT.docx", "Stage-by-stage plan and actual status", "Baseline verified from workbook only; live test blocked."],
        ["JAC-IT07_EXECUTION_EVIDENCE.zip", "Privacy-safe baseline, stage matrix, blocker and code trace", "No fake transaction screenshots or logs."],
        ["FUNCTIONAL_RETEST_VERIFICATION.docx", "Five December 2 targeted cases, screenshot references, preserved initial outcomes", "Evidence inspected in manuscript PDF Appendix D pages 248-262."],
        ["AUTOMATED_TESTING_VERIFICATION.docx", "Historical and current tests, commands, versions and count reconciliation", "Current rerun is on source SHA 6336..."],
        ["FORECASTING_REPRODUCIBILITY_EVIDENCE.zip", "Model source, sanitized series, diagnostics, features, predictions, scripts and logs", "Source workbook is not included; aggregate-only equivalent is included."],
        ["DEPLOYMENT_REVISION_VERIFICATION.docx", "Cloudflare screenshot evidence, Render/Python revision status", "Current live query unavailable from workstation."],
        ["MANUSCRIPT_COPY_PASTE_REVISIONS.docx", "Exact PDF page targets and proposed replacement text", "Apply only after adviser review; manuscript unchanged."],
        ["EVIDENCE_INDEX.docx", "This index", "Use with README."],
        ["README.md", "Package map, results and blockers", "Start here."],
    ]
    table(doc, ["File", "Contents", "Status / use"], rows, [2.0, 2.25, 2.0], 8)
    doc.add_heading("Evidence provenance", level=1)
    for item in [
        "Source checkout: Git SHA " + SOURCE_SHA + "; branch main. The current rerun was performed on this exact revision.",
        "Forecast source workbook: JACDASH_Cleaned_Actual_Sales_2024_2026.xlsx, SHA-256 " + WORKBOOK_SHA + ". The workbook itself is not copied into these packages because it contains client and transaction-reference information.",
        "Privacy-safe forecasting series: monthly totals and contributing record counts for 19 observed months; no client, invoice, PO, SI or DR identifiers.",
        "Manual retests: screenshots are genuine image objects embedded in the user's supplied manuscript PDF, figures D-R01 through D-R15, PDF pages 248-262. The supplied manuscript remains the source; this audit did not recreate or edit those screenshots.",
        "Cloudflare revision evidence: deployment screenshots embedded in the supplied manuscript PDF page 310; raw Cloudflare log file was not separately supplied.",
        "No Supabase or Render write was performed. No current Render/Python deployment version evidence was available.",
    ]:
        bullet(doc, item)
    doc.add_heading("Status definitions", level=1)
    table(doc, ["Status", "Meaning in this package"], [
        ["VERIFIED", "Observed or reproduced from the stated direct evidence, limited to the exact stated scope."],
        ["PARTIALLY VERIFIED", "Evidence supports a portion of the claim but a named check, variant, source, or deployment proof is missing."],
        ["FAILED", "An executed check produced an outcome contrary to its expected result."],
        ["NOT VERIFIED", "Not executed or insufficient evidence; not a claim of success or failure."],
    ], [1.3, 4.95], 8.5)
    doc.add_heading("For manual insertion into thesis", level=1)
    para(doc, "Use the copy-paste document to make author-approved edits. Insert no screenshot placeholder. If JAC-IT07 is later run in staging, add only genuine redacted evidence that follows the same test transaction through source revenue, HTTP request, Python, database persistence, API retrieval, and the refreshed dashboard. Preserve the initial Table 5 results separately.")
    save(doc, "EVIDENCE_INDEX.docx")


def compliance_and_other_docs() -> None:
    manuscript_matrix_doc()
    integration_doc()
    retest_doc()
    automated_doc()
    deployment_doc()
    manuscript_revisions_doc()
    evidence_index_doc()


def safe_diagnostics() -> dict:
    audit = json.loads((OLD_EVIDENCE / "revenue-forecast-audit-2026-12-01.json").read_text(encoding="utf-8"))
    prior = audit["forecast"]
    app = json.loads((APP_E / "appendix_e_results.json").read_text(encoding="utf-8"))
    dataset = app["dataset"]
    forecast = {
        "legacyOneRowXgboostDiagnostic": prior.get("legacyOneRowXgboostDiagnostic"),
        "legacyRecursiveReproduction": prior.get("legacyRecursiveReproduction"),
        "xgboostConfig": prior.get("xgboostConfig"),
        "runtimeVersions": prior.get("runtimeVersions"),
        "featureNames": prior.get("featureNames"),
        "validLagTrainingRows": prior.get("validLagTrainingRows"),
        "dataLimitationWarning": prior.get("dataLimitationWarning"),
        "oneStepEvaluation": prior.get("oneStepEvaluation"),
        "oneStepMayToJuly": prior.get("oneStepMayToJuly"),
        "fixedOrigin": prior.get("fixedOrigin"),
        "horizonEvaluationCoverage": prior.get("horizonEvaluationCoverage"),
        "futureForecast": prior.get("futureForecast"),
    }
    return {
        "dataset": dataset,
        "forecast": forecast,
        "sourceWorkbookSHA256": WORKBOOK_SHA,
        "privacy": "Monthly aggregate and model diagnostics only; transaction-level client/reference fields are excluded.",
    }


def create_forecasting_zip() -> None:
    pkg = EVIDENCE / "forecasting"
    code = pkg / "code"
    data = pkg / "data"
    logs = pkg / "logs"
    runtime = pkg / "runtime"
    for folder in (code, data, logs, runtime):
        folder.mkdir(parents=True, exist_ok=True)
    source_map = {
        SRC / "revenue_forecast.py": code / "revenue_forecast.py",
        SRC / "forecast.py": code / "forecast.py",
        SRC / "sales_report.py": code / "sales_report.py",
        SRC / "reproduce_revenue_forecast_audit.py": code / "reproduce_revenue_forecast_audit.py",
        SRC / "test_revenue_forecast.py": code / "test_revenue_forecast.py",
        SRC / "test_forecast.py": code / "test_forecast.py",
        APP_E / "generate_evidence.py": code / "generate_evidence.py",
        OLD_EVIDENCE / "reproduce_from_monthly_csv.py": code / "reproduce_from_monthly_csv.py",
        OLD_EVIDENCE / "reproduce_horizon_predictions.py": code / "reproduce_horizon_predictions.py",
        EVIDENCE / "reconstruct_legacy_one_row.py": code / "reconstruct_legacy_one_row.py",
        SRC / "requirements.txt": pkg / "requirements.txt",
    }
    for src, dst in source_map.items():
        if src.exists():
            shutil.copy2(src, dst)
    data_map = {
        OLD_EVIDENCE / "monthly_revenue_privacy_safe.csv": data / "monthly_revenue.csv",
        OLD_EVIDENCE / "one_step_predictions_2026-12-01.csv": data / "one_step_predictions.csv",
        OLD_EVIDENCE / "fixed_origin_horizons_1_to_3_predictions_2026-12-01.csv": data / "fixed_origin_horizons_1_to_3_predictions.csv",
        OLD_EVIDENCE / "fixed_origin_horizons_1_to_3_summary_2026-12-01.json": data / "fixed_origin_horizons_1_to_3_summary.json",
        APP_E / "may_july_xgboost_training_features.csv": data / "may_july_xgboost_training_features.csv",
        APP_E / "one_step_predictions.csv": data / "one_step_predictions_with_baselines.csv",
        APP_E / "fixed_origin_predictions_horizons_1_to_3.csv": data / "fixed_origin_predictions.csv",
        APP_E / "appendix_e_results.json": data / "appendix_e_results.json",
    }
    for src, dst in data_map.items():
        if src.exists():
            shutil.copy2(src, dst)
    (data / "sanitized_forecast_diagnostics.json").write_text(json.dumps(safe_diagnostics(), indent=2), encoding="utf-8")
    (runtime / "environment.json").write_text(json.dumps({
        "checkedDate": "2026-12-02",
        "sourceCommit": SOURCE_SHA,
        "python": "3.14.0",
        "numpy": "2.5.3",
        "xgboost": "3.4.1",
        "openpyxl": "3.1.5",
        "php": "8.2.12",
        "node": "24.12.0",
        "npm": "11.6.2",
        "vite": "7.3.6",
        "requirementsFile": "../requirements.txt",
    }, indent=2), encoding="utf-8")
    (pkg / "model_configuration_and_limits.md").write_text(
        "# Model configuration and interpretation\n\n"
        "The primary model is XGBoost reg:squarederror with 30 estimators, max_depth=1, learning_rate=0.03, min_child_weight=1, subsample=1.0, colsample_bytree=1.0, reg_lambda=10.0, reg_alpha=0.0, random_state=42, n_jobs=1, tree_method=hist. The code comments describe a shallow, regularized model for small data; four consecutive monthly observations create only one three-lag supervised row. No tuning history proves that these settings are optimal or were selected before all held-out evaluations. No rows are fabricated to increase sample size.\n\n"
        "May-July 2026 is the primary three-month window because it is the latest three consecutive observed test months in the cleaned data. It is only n=3. The seven-observation expanding one-step result is also necessary because it provides a broader chronological comparison (still very small and spanning discontinuous segments). These two metrics answer different questions.\n\n"
        "The fixed-origin three-month aggregate metrics score the April 2026 origin's complete recursive May-July block as one three-observation set. Lead-specific errors are the May (lead 1), June (lead 2), and July (lead 3) rows in fixed_origin_horizons_1_to_3_predictions.csv. Do not conflate those per-lead errors with expanding one-step predictions, which refit after each actual month becomes known.\n\n"
        "The previous repeated PHP 708,755 outputs are reconstructed from a one-row fit under the current XGBoost 3.4.1 configuration: 30 trees, 30 single leaves, zero split nodes, base_score [7.08755E5]. The included script also reconstructs the one-row Random Forest and Naive values. This establishes a technical mechanism under the current environment, not the exact earlier deployed binary or an original request log.\n\n"
        "Linear Regression uses seven features plus an intercept with very few lag rows; at the four-month minimum the design is underdetermined. Predictions can be unstable or extreme. The implementation clips negative revenue to zero, which creates a floor and can conceal negative raw extrapolations.\n", encoding="utf-8")
    (logs / "test-rerun-2026-12-02.log").write_bytes((EVIDENCE / "test-rerun-2026-12-02.log").read_bytes())
    for name in ["python-tests-2026-12-01.log", "workbook-reproduction-2026-12-01.log", "php-checks-2026-12-01.log", "frontend-unit-2026-12-01.log", "typecheck-2026-12-01.log", "build-2026-12-01.log"]:
        src = OLD_EVIDENCE / name
        if src.exists():
            shutil.copy2(src, logs / name)
    # Extract only the genuine test-output screenshot from the supplied 313-page PDF.
    img = EVIDENCE / "figure-audit" / "page-296-img-1.png"
    if img.exists():
        shutil.copy2(img, logs / "manuscript-appendix-F-page-296-python-test-screenshot.png")
    (logs / "historical-log-availability.md").write_text(
        "The November 28, 2026 run is supported by the named test methods and the genuine terminal screenshot embedded in the supplied manuscript PDF page 296. The original standalone raw log and metadata tying interpreter/commit to that capture were not supplied. Do not label this package as containing a raw November 28 log. The complete Dec 1 log and fresh Dec 2 execution log are included separately.\n", encoding="utf-8")
    (pkg / "README.md").write_text(
        "# Forecasting reproducibility evidence\n\n"
        "This package preserves the corrected local revenue-forecasting evidence. It contains source files, test assertions, metric/prediction outputs, monthly aggregate data, sanitized diagnostics, a previous one-row reconstruction script, and local execution logs. The original cleaned workbook is not included because it contains client names and transaction references. Its SHA-256 is " + WORKBOOK_SHA + ".\n\n"
        "## Reproduction\n\n"
        "Use Python 3.14.0 with the recorded package versions. In this directory run `python code/reconstruct_legacy_one_row.py` for the one-row diagnostic. For the privacy-safe future forecast use the included aggregate CSV script as described in code/reproduce_from_monthly_csv.py. For the 1/2/3 month holdout comparison run code/reproduce_horizon_predictions.py. Current repository-relative commands and source workbook replay are documented in the included scripts and Appendix E.\n\n"
        "## Interpretation\n\n"
        "The May-July one-step window and the seven-observation one-step set are separate. The fixed-origin aggregate three-month metrics use one April origin; the lead-specific May/June/July errors remain separate rows. The small, discontinuous series supports exploratory reproducibility, not model superiority or operational reliability. The one-row legacy reconstruction is an explanatory reconstruction under the current XGBoost library/configuration, not definitive proof of an earlier production binary.\n\n"
        "## Privacy and scope\n\n"
        "Included CSVs contain monthly totals/record counts and model values only. No client, email, invoice, PO, SI, or DR data are included. No Supabase data was read or written for this evidence package.\n", encoding="utf-8")
    zip_path = OUT / "FORECASTING_REPRODUCIBILITY_EVIDENCE.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(pkg.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(pkg.parent).as_posix())


def write_readme() -> None:
    text = f"""# JACDASH Final Adviser Verification

Prepared {REPORT_DATE}. The 313-page manuscript was reviewed but not edited. No application code, Supabase records/schema, production configuration, or deployment was changed. Nothing was committed or pushed.

## Required deliverables

- FINAL_ADVISER_COMPLIANCE_MATRIX.docx
- JAC-IT07_END_TO_END_INTEGRATION_REPORT.docx
- JAC-IT07_EXECUTION_EVIDENCE.zip
- FUNCTIONAL_RETEST_VERIFICATION.docx
- AUTOMATED_TESTING_VERIFICATION.docx
- FORECASTING_REPRODUCIBILITY_EVIDENCE.zip
- DEPLOYMENT_REVISION_VERIFICATION.docx
- MANUSCRIPT_COPY_PASTE_REVISIONS.docx
- EVIDENCE_INDEX.docx
- README.md

## Main results

- Current tested local revision: `{SOURCE_SHA}` on `main`, matching `origin/main`.
- Fresh local checks on Dec 2 passed: 25 Python tests, 21 frontend unit tests, 14 PHP assertions, PHP lint 4/4, Python syntax check, TypeScript check, and Vite build. Vite reports a non-failing chunk-size advisory.
- Workbook-only baseline: 222 included records, 19 observed months, PHP 12,425,321.50; original workbook SHA-256 `{WORKBOOK_SHA}`. Unreported months remain missing.
- The supplied manuscript contains five December 2 retest records and genuine embedded screenshots. The original 78-case result stays 73 passed, 2 failed, 3 blocked. JAC-TC12.6 proves a reused-link path, not timed expiry. Appendix F's reviewer sign-off is dated Dec 1, before those retests.
- JAC-IT07 is NOT VERIFIED. No separate staging/local Supabase environment was found; the existing Backend/.env was not used for writes. Only the workbook baseline and code-path inspection were completed.
- Cloudflare source revision is PARTIALLY VERIFIED from Nov 28 screenshots in the manuscript (short SHA 6336ba9, matching local full SHA). Render PHP and Python deployment revisions are NOT VERIFIED. Read-only public GETs from this workstation failed DNS resolution.
- Manuscript corrections are proposals. The stale Table 9 narrative, Vite version note, Appendix F sign-off chronology, contents page numbers, and Supabase screenshot placeholders require author action.

## Folder contents

`evidence/` contains the fresh test log, sanitized JAC-IT07 baseline, package-build scripts, and legacy reconstruction output. The forecasting ZIP contains source, data, diagnostics, scripts, and logs. No source workbook, client-level transaction rows, or secrets are included.

## Required human actions

1. Obtain an isolated staging Supabase/API environment and authorized test users before executing JAC-IT07.
2. Obtain the Render deploy/revision record and deployed Python source or image hash.
3. Ask the actual reviewer to review the Dec 2 evidence and issue an accurately dated sign-off; verify the tester identity from original records.
4. Confirm the revised Pending-to-Processing status with the stakeholder; the old Confirmed value was not retested.
5. Obtain the official UB Research Ethics Committee determination. The manuscript says final clearance was not established; do not state approval without the official record.
6. Preserve Appendix G's signed acknowledgment and obtain the original and signatory/supporting records; do not replace it.
7. Apply copy-ready changes only after adviser review, remove screenshot placeholders, refresh fields/contents, and render the final manuscript.

See EVIDENCE_INDEX.docx for detailed provenance and statuses. The exact adviser comment sheet was not separately supplied; the compliance matrix maps the seven task workstreams in the request.
"""
    (OUT / "README.md").write_text(text, encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    make_it07_evidence()
    compliance_and_other_docs()
    create_forecasting_zip()
    write_readme()


if __name__ == "__main__":
    main()
