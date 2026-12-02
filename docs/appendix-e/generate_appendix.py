"""Build the reproducible Appendix E DOCX from sanitized evidence files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
OUT = HERE / "Appendix_E_Forecasting_Technical_Documentation.docx"
BLUE = "1F4E78"
PALE = "EAF1F8"
GRID = "D9E2F3"
BLACK = "000000"


def read_json(name: str) -> dict:
    return json.loads((EVIDENCE / name).read_text(encoding="utf-8"))


def read_csv(name: str) -> list[dict[str, str]]:
    with (EVIDENCE / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_borders(cell, color: str = GRID) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_cell_margins(cell, top=75, start=85, bottom=75, end=85) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    margins = tc_pr.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tc_pr.append(margins)
    for edge, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def set_page_number(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, instruction, separate, text, end):
        run._r.append(element)


doc = Document()
section = doc.sections[0]
section.page_width = Inches(8.5)
section.page_height = Inches(11)
section.top_margin = Inches(0.68)
section.bottom_margin = Inches(0.68)
section.left_margin = Inches(0.68)
section.right_margin = Inches(0.68)
section.header_distance = Inches(0.32)
section.footer_distance = Inches(0.34)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Aptos"
normal.font.size = Pt(9.5)
normal.font.color.rgb = RGBColor.from_string(BLACK)
normal.paragraph_format.space_after = Pt(5)
normal.paragraph_format.line_spacing = 1.08
for name, size in (("Title", 23), ("Heading 1", 15), ("Heading 2", 11.5), ("Heading 3", 10)):
    style = styles[name]
    style.font.name = "Aptos Display" if name in {"Title", "Heading 1"} else "Aptos"
    style.font.size = Pt(size)
    style.font.bold = name != "Title" or True
    style.font.color.rgb = RGBColor.from_string(BLACK)
    style.paragraph_format.keep_with_next = True
    style.paragraph_format.space_before = Pt(10 if name != "Title" else 0)
    style.paragraph_format.space_after = Pt(5)
    if name == "Title" and style._element.pPr is not None:
        title_border = style._element.pPr.find(qn("w:pBdr"))
        if title_border is not None:
            style._element.pPr.remove(title_border)

header = section.header.paragraphs[0]
header.text = "JACDASH ASIA CORP.  |  APPENDIX E"
header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
header.runs[0].font.name = "Aptos"
header.runs[0].font.size = Pt(8)
header.runs[0].font.color.rgb = RGBColor(90, 102, 116)
footer = section.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
rr = footer.add_run("Revenue Forecasting Technical Documentation  ·  ")
rr.font.name = "Aptos"
rr.font.size = Pt(8)
rr.font.color.rgb = RGBColor(90, 102, 116)
set_page_number(footer)


def para(text: str = "", style: str | None = None, bold_prefix: str | None = None):
    p = doc.add_paragraph(style=style)
    if bold_prefix and text.startswith(bold_prefix):
        p.add_run(bold_prefix).bold = True
        p.add_run(text[len(bold_prefix):])
    else:
        p.add_run(text)
    return p


def heading(text: str, level: int = 1):
    return doc.add_heading(text, level=level)


def fmt_php(value) -> str:
    if value in (None, ""):
        return "—"
    return f"₱{float(value):,.2f}"


def fmt_pct(value, digits=2) -> str:
    if value in (None, ""):
        return "—"
    return f"{float(value):,.{digits}f}%"


def add_table(title: str, headers: list[str], rows: list[list[str]], widths: list[float] | None = None, font_size: float = 7.4):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(title)
    run.bold = True
    run.font.name = "Aptos"
    run.font.size = Pt(9)
    table = doc.add_table(rows=1, cols=len(headers))
    table.autofit = False
    table.style = "Table Grid"
    if widths:
        for col, width in zip(table.columns, widths):
            col.width = Inches(width)
    head = table.rows[0]
    repeat_table_header(head)
    prevent_row_split(head)
    for i, label in enumerate(headers):
        cell = head.cells[i]
        cell.text = str(label)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_shading(cell, BLUE)
        set_cell_borders(cell)
        set_cell_margins(cell)
        if widths:
            cell.width = Inches(widths[i])
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.name = "Aptos"
            run.font.size = Pt(font_size)
            run.font.color.rgb = RGBColor(255, 255, 255)
        cell.paragraphs[0].paragraph_format.space_after = Pt(0)
    for row_index, values in enumerate(rows):
        cells = table.add_row().cells
        prevent_row_split(table.rows[-1])
        for col_index, value in enumerate(values):
            cell = cells[col_index]
            cell.text = str(value)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_borders(cell)
            set_cell_margins(cell)
            if row_index % 2 == 1:
                set_cell_shading(cell, PALE)
            if widths:
                cell.width = Inches(widths[col_index])
            pcell = cell.paragraphs[0]
            pcell.paragraph_format.space_after = Pt(0)
            pcell.paragraph_format.line_spacing = 1.0
            if col_index > 1 and all(ch in "₱0123456789.,%—- " for ch in str(value)):
                pcell.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            for run in pcell.runs:
                run.font.name = "Aptos"
                run.font.size = Pt(font_size)
                run.font.color.rgb = RGBColor.from_string(BLACK)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_code(text: str):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.18)
    p.paragraph_format.right_indent = Inches(0.18)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.0
    ppr = p._p.get_or_add_pPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:fill"), "F2F4F7")
    ppr.append(shade)
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(7.7)
    run.font.color.rgb = RGBColor(34, 46, 58)
    return p


d = read_json("appendix_e_results.json")
dataset = d["dataset"]
forecast = d["forecast"]
monthly = dataset["observed_months"]
one_step = read_csv("one_step_predictions.csv")
features = read_csv("may_july_xgboost_training_features.csv")
fixed = read_csv("fixed_origin_predictions_horizons_1_to_3.csv")
method_labels = {
    "xgboost": "XGBoost",
    "random_forest": "Random Forest",
    "linear_regression": "Linear Regression",
    "naive": "Naive Forecast",
    "moving_average_3": "Three-Month Moving Average",
}
method_order = list(method_labels)
month_segment = {}
for i, m in enumerate(monthly):
    label = m["month"]
    if i == 0 or (int(label[:4]) * 12 + int(label[5:7]) - 1) - (int(monthly[i - 1]["month"][:4]) * 12 + int(monthly[i - 1]["month"][5:7]) - 1) != 1:
        segment = 1 if i == 0 else segment + 1
    month_segment[label] = segment
one_step_test_months = {r["period"] for r in one_step if r["method"] == "xgboost"}

# Cover and scope
p = doc.add_paragraph(style="Title")
p.add_run("Appendix E")
ppr = p._p.get_or_add_pPr()
title_border = ppr.find(qn("w:pBdr"))
if title_border is not None:
    ppr.remove(title_border)
p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(9)
r = p.add_run("Revenue Forecasting Technical Documentation")
r.bold = True
r.font.name = "Aptos Display"
r.font.size = Pt(15)
r.font.color.rgb = RGBColor.from_string(BLACK)
para("JacDASH Pharmaceutical Management System")
para("Evidence date: 27 November 2026  |  Currency: Philippine pesos (PHP)")
para(
    "This appendix documents the cleaned historical revenue workbook, the implemented XGBoost and baseline forecasting procedures, "
    "and locally reproducible evaluation outputs. The figures below were replayed from the source workbook and checked against the "
    "project audit evidence. Evaluation predictions and future projections are reported separately. The short and discontinuous series "
    "supports only exploratory comparisons; it does not establish reliable long-horizon accuracy or general model superiority."
)
para(
    "The replay is workbook-only. It did not read or write Supabase records and did not include paid-and-delivered system orders. "
    "No authenticated production dashboard session was available for this documentation run, so screenshots are not represented as captured evidence."
)

heading("E.1 Dataset Preparation", 1)
para(
    f"The source was {dataset['filename']} (SHA-256 {dataset['sha256']}). Clean Sales Records supplied included transaction rows; "
    "Monthly Revenue was the model input after reconciliation. The 222 included transaction amounts reconcile exactly to the monthly "
    f"totals of {fmt_php(dataset['monthly_revenue_total_php'])} across {len(monthly)} observed months."
)
para(
    "Worksheet roles were reviewed: Overview contains workbook notes; Clean Sales Records is the primary transaction source; Monthly Revenue is the "
    "reconciled forecasting series; Reference Documents is supporting documentation and is not imported as sales; Review Flags contains quality metadata; "
    "and Excluded Cancellations contains cancelled rows that are not included in revenue."
)
summary_rows = [
    ["Included sales transactions", str(dataset["included_transactions"])],
    ["Possible-duplicate rows excluded", str(dataset["excluded_possible_duplicates"])],
    ["Review rows excluded and unresolved", str(dataset["excluded_review_rows"])],
    ["Invalid included transactions", str(dataset["invalid_rows"])],
    ["Reference-document rows excluded from transaction import", str(dataset["reference_document_rows_not_imported"])],
    ["Cancellation rows excluded", str(dataset["excluded_cancellations"])],
    ["Observed monthly revenue values", f"{len(monthly)} ({monthly[0]['month']} to {monthly[-1]['month']})"],
    ["Reconciled revenue total", fmt_php(dataset["monthly_revenue_total_php"])],
    ["Transaction-to-monthly reconciliation differences", "0"],
]
add_table("Table E.1. Cleaned dataset summary", ["Measure", "Verified value"], summary_rows, [4.55, 2.55], 8)

para(
    "No unreported month was converted to zero. The 12 unreported months between the first and last observed months are August–December 2024, "
    "January–June 2025, and December 2025. They split the observations into three independent contiguous segments. Two excluded review rows "
    "remain unresolved: both have missing or invalid dates; one also lacks quantity, and the other has an unknown Government/Private classification. "
    "They were not corrected or included. The two rows explicitly flagged as possible duplicates remain excluded. Repeated PO, SI, or DR references "
    "among included rows were not automatically deduplicated because a reference may cover multiple legitimate line items. Six cancellation rows and "
    "83 reference-document rows were excluded from transaction totals. Source notes warn that some months may be partial; the workbook does not prove "
    "complete source coverage."
)
monthly_rows = []
for row in monthly:
    role = "One-step test month" if row["month"] in one_step_test_months else "Observed history"
    monthly_rows.append([row["month"], fmt_php(row["revenue_php"]), str(row["transaction_count"]), f"Segment {month_segment[row['month']]}", role])
add_table(
    "Table E.2. Observed monthly revenue and chronological segment", 
    ["Month", "Revenue (PHP)", "Rows", "Segment", "Evaluation role"], monthly_rows,
    [0.83, 1.25, 0.55, 0.78, 2.45], 7.8,
)
para("The forecast target is monthly sales amount/revenue in PHP. Quantity sold and unit price are not model targets.")

heading("E.2 Training and Testing Data", 1)
para(
    "Training rows are built from three consecutive observed monthly revenues within a contiguous segment. A missing calendar month ends a segment; "
    "no lag crosses that gap. The resulting row uses calendar time and month seasonality plus three prior revenue lags and their mean. At least four "
    "consecutive observed months are required to attempt training; this creates one lagged training row and is a minimum, not a reliability threshold."
)
para(
    "In expanding one-step evaluation, every test prediction uses only earlier observed values. Fitted models are refit at each fold. After the "
    "actual value for a test month becomes available, it may enter the next fold's training rows and lag context. Naive and moving-average methods are "
    "recomputed from actual preceding values rather than fitted estimators."
)
one_step_xgb = {r["period"]: r for r in one_step if r["method"] == "xgboost"}
train_counts = [1, 2, 4, 6, 7, 8, 9]
fold_rows = []
for index, target in enumerate(sorted(one_step_xgb)):
    r = one_step_xgb[target]
    fold_rows.append([r["originPeriod"], target, str(train_counts[index]), fmt_php(r["actualRevenue"]), fmt_php(r["predictedRevenue"])])
add_table(
    "Table E.3. Expanding one-step XGBoost folds", 
    ["Forecast origin", "Test target", "Training rows", "Actual revenue", "XGBoost prediction"],
    fold_rows, [1.08, 0.92, 0.82, 1.48, 1.56], 7.5,
)
para(
    "The seven one-step test months are June and July 2024, November 2025, and May through August 2026. Their XGBoost training-row counts are "
    "1, 2, 4, 6, 7, 8, and 9. For the May, June, and July 2026 folds, the fitted-model training sets contain 6, 7, and 8 rows respectively; "
    "the latter two sets add the preceding month's actual revenue as a new lagged target."
)
feature_rows_doc = []
for r in features:
    if r["evaluation_target_month"] != "2026-07":
        continue
    vector = (
        f"time={float(r['time_index']):g}; sin={float(r['month_sin']):.6f}; cos={float(r['month_cos']):.6f}; "
        f"lag1={float(r['lag_1']):,.2f}; lag2={float(r['lag_2']):,.2f}; lag3={float(r['lag_3']):,.2f}; "
        f"mean3={float(r['mean_lag_3']):,.2f}"
    )
    feature_rows_doc.append([r["training_target_month"], r["input_months"], vector, fmt_php(r["training_target_revenue_php"])])
add_table(
    "Table E.4. Exact lagged training observations available to the July 2026 one-step fold",
    ["Training target", "Three input months", "Feature vector", "Target revenue"],
    feature_rows_doc, [0.9, 1.52, 3.55, 1.02], 6.9,
)
para(
    "Feature-vector order is time index, month sine, month cosine, lag 1, lag 2, lag 3, and the arithmetic mean of those three lags. "
    "Table E.4 shows the eight unique training rows available at the July 2026 fold; the May fold uses the first six, and the June fold uses the first seven."
)

heading("E.3 Model Configurations", 1)
para("The recorded interpreter was Python 3.14.0, NumPy 2.5.3, and XGBoost 3.4.1. All revenue predictions are clipped at zero or above.")
config_rows = [
    ["XGBoost", "XGBRegressor; objective reg:squarederror; 30 estimators; max depth 1; learning rate 0.03; min_child_weight 1; subsample 1.0; colsample_bytree 1.0; reg_lambda 10; reg_alpha 0; hist; n_jobs 1; seed/random_state 42; verbosity 0."],
    ["Random Forest", "Project's deterministic bootstrap CART ensemble; 100 trees; max depth 3; minimum child size 2; stop splitting below 4 sampled rows; sqrt(7) feature subset; squared-error split criterion; mean-valued leaves; seed 42."],
    ["Linear Regression", "Ordinary least squares via NumPy least-squares on an intercept plus the same seven predictors; rcond=None."],
    ["Naive Forecast", "Most recent observed revenue is used as the prediction; fixed-origin forecasts repeat the origin value."],
    ["Three-Month Moving Average", "Arithmetic mean of the three immediately preceding values; in fixed-origin recursion, later steps use earlier predictions as lags."],
]
add_table("Table E.5. Forecasting methods and exact settings", ["Method", "Implementation and settings"], config_rows, [1.35, 5.65], 7.2)
para(
    "XGBoost was actually fitted for each reported fitted-model evaluation fold; the execution evidence records no fallback. In May–July one-step "
    "evaluation it was refitted seven times across the full evaluation (including once per May, June, and July fold). In the fixed-origin three-month "
    "evaluation it was fitted once at the April 2026 origin, using six valid lag rows, then recursively predicted the three targets without refitting."
)

heading("E.4 One-Step-Ahead Historical Evaluation", 1)
para(
    "These are expanding one-step historical predictions, not future projections and not fixed-origin three-month predictions. Each target has its own "
    "immediately preceding origin. Absolute percentage error is |actual − predicted| / |actual| × 100. MAE is mean absolute error; MAPE is mean absolute "
    "percentage error for nonzero actuals; RMSE is the square root of mean squared error."
)
prediction_rows = []
for name in method_order:
    for r in sorted((x for x in one_step if x["method"] == name), key=lambda x: x["period"]):
        prediction_rows.append([
            method_labels[name], r["originPeriod"], r["period"], "1", fmt_php(r["actualRevenue"]),
            fmt_php(r["predictedRevenue"]), fmt_php(r["absoluteError"]), fmt_pct(r["absolutePercentageError"], 6),
        ])
add_table(
    "Table E.6. Complete expanding one-step evaluation predictions for all five methods",
    ["Method", "Origin", "Target", "H", "Actual (PHP)", "Predicted (PHP)", "Abs. error", "APE"],
    prediction_rows, [1.15, 0.73, 0.73, 0.3, 1.0, 1.0, 1.0, 0.76], 6.4,
)
checks = forecast["one_step_metrics_independently_recomputed"]
metrics_mj = []
metrics_all = []
for name in method_order:
    entry = checks[name]
    a = entry["may_july_three_observations"]
    b = entry["all_seven_observations"]
    metrics_mj.append([method_labels[name], fmt_php(a["mae"]), fmt_pct(a["mape"]), fmt_php(a["rmse"]), str(a["testObservations"])])
    metrics_all.append([method_labels[name], fmt_php(b["mae"]), fmt_pct(b["mape"]), fmt_php(b["rmse"]), str(b["testObservations"])])
add_table("Table E.7. One-step metrics for May–July 2026 (three observations)", ["Method", "MAE (PHP)", "MAPE", "RMSE (PHP)", "n"], metrics_mj, [2.2, 1.35, 1.0, 1.35, 0.5], 7.6)
add_table("Table E.8. One-step metrics across all seven test observations", ["Method", "MAE (PHP)", "MAPE", "RMSE (PHP)", "n"], metrics_all, [2.2, 1.35, 1.0, 1.35, 0.5], 7.6)
para(
    "An independent standard-library calculation from the stored actual/predicted rows reproduces all reported MAE, MAPE, and RMSE values in Tables E.7–E.8. "
    "The seven-month MAPE values are high because the sparse, volatile series includes small-revenue test months. The three-month subset is not a substitute for the fixed-origin three-month evaluation in E.5."
)

heading("E.5 Fixed-Origin Evaluation", 1)
para(
    "Fixed-origin evaluation fits once at each origin and recursively forecasts a block. It does not insert its own predictions as if they were actual observations, "
    "and it does not refit within a block. The evaluation uses the latest contiguous January–August 2026 segment. Horizon folds are chronological and non-overlapping."
)

for horizon in (1, 2, 3):
    horizon_rows = []
    for name in method_order:
        for r in sorted((x for x in fixed if int(x["evaluation_horizon"]) == horizon and x["method"] == name), key=lambda x: (x["originPeriod"], x["period"])):
            horizon_rows.append([
                method_labels[name], r["originPeriod"], f"{r['horizon']} / {r['period']}", fmt_php(r["actualRevenue"]),
                fmt_php(r["predictedRevenue"]), fmt_php(r["absoluteError"]), fmt_pct(r["absolutePercentageError"], 6),
            ])
    title = f"Table E.{8 + horizon}. Fixed-origin {horizon}-month evaluation predictions" if horizon in (1, 2) else "Table E.11. Fixed-origin three-month evaluation predictions"
    add_table(
        title, ["Method", "Origin", "Step / target", "Actual (PHP)", "Predicted (PHP)", "Absolute error", "APE"],
        horizon_rows, [1.22, 0.8, 1.05, 1.03, 1.05, 1.05, 0.85], 6.7,
    )
    info = forecast["fixed_origin_by_horizon"][str(horizon)]
    folds = info["foldCount"]
    ntest = info["models"]["xgboost"]["metrics"]["testObservations"]
    if horizon == 1:
        para(f"Horizon 1 uses {folds} origins and {ntest} test targets (May–August 2026).")
    elif horizon == 2:
        para(f"Horizon 2 uses {folds} non-overlapping origins and {ntest} test targets (May–June and July–August 2026).")
    else:
        para(f"Horizon 3 uses one origin (April 2026) and three targets (May–July 2026); each fitted method has six training rows at that origin.")

horizon_metric_rows = []
for horizon in (1, 2, 3):
    info = forecast["fixed_origin_by_horizon"][str(horizon)]
    for name in method_order:
        item = info["models"][name]
        m = item["metrics"]
        horizon_metric_rows.append([
            str(horizon), method_labels[name], str(item["foldCount"]), str(m["testObservations"]),
            fmt_php(m["mae"]), fmt_pct(m["mape"]), fmt_php(m["rmse"]),
        ])
add_table(
    "Table E.12. Fixed-origin metrics by evaluation horizon",
    ["Months ahead", "Method", "Folds", "n", "MAE (PHP)", "MAPE", "RMSE (PHP)"],
    horizon_metric_rows, [0.82, 1.65, 0.55, 0.45, 1.25, 0.82, 1.25], 7.0,
)
para(
    "No six- or twelve-month chronological holdout is available while retaining four consecutive months of training context in the latest eight-month segment. "
    "The three-month metrics are based on one fold and three outcomes. They are descriptive of this single block and do not validate dependable future accuracy."
)

heading("E.6 Future Three-Month Projection", 1)
para(
    "The following values are generated after fitting XGBoost with all 10 valid lagged training rows across the observed contiguous segments and using the latest "
    "eight consecutive observations, January–August 2026, as recursive context. They are future estimates, not observed actuals and not the historical test predictions above."
)
future_rows = [[row["period"], fmt_php(row["forecastRevenue"])] for row in forecast["future_three_month_forecast"]]
add_table("Table E.13. Workbook-only future three-month revenue projection", ["Forecast month", "Predicted revenue (PHP)"], future_rows, [2.2, 2.3], 8)
para(
    'The dashboard warning states: “AI can make mistakes. Revenue forecasts are estimates based on limited historical sales data and may differ significantly from actual results. '
    'These predictions should be used as supplementary planning information, not as the sole basis for business decisions. Historical evaluation results do not guarantee the accuracy of future forecasts.” '
    "These projected amounts are supplementary planning information only."
)

heading("E.7 Implementation and Reproduction", 1)
para("The implementation is in Backend/python/revenue_forecast.py. It reads monthly revenue amounts, constructs only valid within-segment lag rows, fits XGBoost and the fitted baselines, evaluates chronological folds, then returns separate historical evaluation and future forecast structures.")
para("The feature vector is constructed directly from the three immediately preceding actual or recursively forecast values and the target calendar month:")
add_code(
    "FEATURE_NAMES = [\"time_index\", \"month_sin\", \"month_cos\", \"lag_1\", \"lag_2\", \"lag_3\", \"mean_lag_3\"]\n\n"
    "def feature_row(index, values, calendar_ordinal, time_index=None):\n"
    "    month = calendar_ordinal % 12\n"
    "    return [\n"
    "        float(index if time_index is None else time_index),\n"
    "        math.sin(2 * math.pi * month / 12),\n"
    "        math.cos(2 * math.pi * month / 12),\n"
    "        float(values[index - 1]), float(values[index - 2]), float(values[index - 3]),\n"
    "        float(sum(values[index - 3:index]) / 3),\n"
    "    ]"
)
para("The fitted XGBoost configuration recorded in the source is:")
add_code(
    "XGBOOST_CONFIG = {\n"
    "    \"objective\": \"reg:squarederror\", \"n_estimators\": 30, \"max_depth\": 1,\n"
    "    \"learning_rate\": 0.03, \"min_child_weight\": 1, \"subsample\": 1.0,\n"
    "    \"colsample_bytree\": 1.0, \"reg_lambda\": 10.0, \"reg_alpha\": 0.0,\n"
    "    \"random_state\": 42, \"n_jobs\": 1, \"tree_method\": \"hist\",\n"
    "}"
)
para("The fixed-origin evaluation selects origins separated by the requested block size, fits once at each origin, and scores the full recursively generated block:")
add_code(
    "origins = list(range(MIN_MONTHS - 1, len(values) - evaluation_horizon, evaluation_horizon))\n"
    "...\n"
    "predicted = predict_recursive(\n"
    "    model_name, observed, evaluation_horizon, training_start_ordinal,\n"
    "    training_x=x, training_y=y, global_start_ordinal=month_number(months[0]),\n"
    ")"
)
para("Table E.5 and the evidence JSON provide the recorded model settings, fold feature rows, and execution diagnostics. The source path and exact reproduction commands are provided below.")
para("Reproduction from the repository root, using the cleaned workbook and existing backend virtual environment:")
add_code(
    'Backend\\.venv\\Scripts\\python.exe Backend\\python\\reproduce_revenue_forecast_audit.py "C:\\Users\\Erkiyel\\Downloads\\JACDASH_Cleaned_Actual_Sales_2024_2026.xlsx" --horizon 3 --output docs\\appendix-e\\evidence\\reproduced_audit.json'
)
para("To regenerate the sanitized Appendix E evidence tables and the one-, two-, and three-month fixed-origin fold outputs:")
add_code(
    'Backend\\.venv\\Scripts\\python.exe docs\\appendix-e\\evidence\\generate_evidence.py "C:\\Users\\Erkiyel\\Downloads\\JACDASH_Cleaned_Actual_Sales_2024_2026.xlsx"'
)
para("Verified local checks dated 27 November 2026: Python forecasting tests 10/10 passed; frontend unit tests 21/21 passed; TypeScript typecheck passed; Vite production build passed; PHP syntax checks passed for Backend/php/index.php and Backend/php/forecast-sales.php; workbook audit and forecast.py JSON-stdin smoke returned exit code 0. The build retains a non-failing large-chunk-size warning. The full recorded log is in evidence/verification-commands.log.")
para("Not verified: authenticated POST /api/admin/forecasts/run, PHP-to-Supabase forecast persistence/retrieval, inclusion of system-order revenue, or a newly saved forecast displayed in an authenticated browser. The local Supabase request failed before an HTTP response. No production records were changed by this replay.")

heading("E.8 Dashboard Screenshots", 1)
para(
    "No genuine screenshots were captured because no authenticated deployed dashboard session was available in this run. The screenshots folder intentionally contains no fabricated interface images. "
    "Capture the following from the deployed application after signing in with an authorized test account; redact customer or other private records before adding thesis copies."
)
for text in [
    "Figure E.1. Historical Evaluation Details — show the one-step expanding prediction rows, model refit note, and historical evaluation metrics.",
    "Figure E.2. Fixed-origin three-month evaluation and model comparison — show the April 2026 origin, May–July targets, and limited-fold context.",
    "Figure E.3. Future three-month revenue projection — show the future-month chart and the visible AI forecast warning.",
]:
    p = para(text)
    p.paragraph_format.left_indent = Inches(0.22)
    p.paragraph_format.space_after = Pt(4)
para("Insert each genuine screenshot immediately after its corresponding caption in the thesis manuscript. Manual capture instructions and verification limits are listed in docs/appendix-e/README.md.")

heading("Evidence and Reproducibility Notes", 1)
para(
    "All historical and prediction values in this appendix are reproduced from the named workbook and the current local forecasting source. "
    "The evidence bundle contains aggregate-only monthly data, fold predictions, the May–July fold training features, independently recalculated metrics, "
    "model execution metadata, and the previously recorded test log. It excludes transaction-level client names and invoice references."
)
para("Evidence date reflects the recorded local audit date; it is not a timestamp of a live production forecast.")

doc.core_properties.title = "Appendix E Revenue Forecasting Technical Documentation"
doc.core_properties.subject = "Verified JACDASH revenue forecasting evidence"
doc.core_properties.author = "JacDASH Asia Corp."
doc.core_properties.keywords = "revenue forecasting, XGBoost, chronological evaluation, thesis appendix"
doc.save(OUT)
print(OUT)
