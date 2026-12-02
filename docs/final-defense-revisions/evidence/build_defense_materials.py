from __future__ import annotations

import csv, json, math, shutil, zipfile, hashlib
from pathlib import Path
from datetime import date
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'docs' / 'final-defense-revisions'
EVID = OUT / 'evidence'
SCREEN = OUT / 'SCREENSHOTS'
AUDIT_PATH = EVID / 'revenue-forecast-audit-2026-12-01.json'
AUDIT = json.loads(AUDIT_PATH.read_text(encoding='utf-8'))
D = AUDIT['dataset']; F = AUDIT['forecast']
MODELS = [('xgboost','XGBoost'),('random_forest','Random Forest'),('linear_regression','Linear Regression'),('naive','Naive Forecast'),('moving_average_3','Three-Month Moving Average')]

def money(x):
    return '₱' + format(float(x), ',.2f')

def pct(x):
    return '—' if x is None else f'{float(x):.2f}%'

def shade(cell, fill):
    pr = cell._tc.get_or_add_tcPr(); shd = OxmlElement('w:shd'); shd.set(qn('w:fill'), fill); pr.append(shd)

def set_repeat_table_header(row):
    trPr=row._tr.get_or_add_trPr(); el=OxmlElement('w:tblHeader'); el.set(qn('w:val'),'true'); trPr.append(el)

def set_cell_padding(cell, top=70, start=80, bottom=70, end=80):
    tc=cell._tc; pr=tc.get_or_add_tcPr(); mar=OxmlElement('w:tcMar')
    for k,v in [('top',top),('start',start),('bottom',bottom),('end',end)]:
        el=OxmlElement('w:'+k); el.set(qn('w:w'),str(v)); el.set(qn('w:type'),'dxa'); mar.append(el)
    pr.append(mar)

def set_page_field(p):
    fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); p._p.append(fld)

def make_doc(title, subtitle=None, compact=False):
    doc=Document(); sec=doc.sections[0]
    sec.top_margin=Inches(.72 if compact else .85); sec.bottom_margin=Inches(.72 if compact else .85)
    sec.left_margin=Inches(.7 if compact else .8); sec.right_margin=Inches(.7 if compact else .8)
    styles=doc.styles
    normal=styles['Normal']; normal.font.name='Times New Roman'; normal.font.size=Pt(10.5 if compact else 11)
    normal._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman')
    normal.paragraph_format.space_after=Pt(5); normal.paragraph_format.line_spacing=1.08
    for name,size in [('Title',18),('Heading 1',14),('Heading 2',12),('Heading 3',11)]:
        s=styles[name]; s.font.name='Times New Roman'; s.font.size=Pt(size); s.font.bold=name!='Title'; s.font.color.rgb=RGBColor(25,53,77)
        s._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman'); s.paragraph_format.keep_with_next=True
    p=doc.add_paragraph(style='Title'); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run(title)
    if subtitle:
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=p.add_run(subtitle); r.italic=True; r.font.size=Pt(10); r.font.color.rgb=RGBColor(85,100,115)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=p.add_run('JacDASH Asia Corp.  |  1 December 2026'); r.font.size=Pt(9); r.font.color.rgb=RGBColor(85,100,115)
    footer=sec.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run('Defense revision materials  •  1 December 2026  •  Page ')
    set_page_field(footer)
    doc.core_properties.author='JacDASH project team'; doc.core_properties.subject='Local verification and thesis revision support'
    return doc

def add_p(doc, text='', style=None, bold_lead=None):
    p=doc.add_paragraph(style=style)
    if bold_lead and text.startswith(bold_lead): p.add_run(bold_lead).bold=True; p.add_run(text[len(bold_lead):])
    else: p.add_run(text)
    return p

def add_bullets(doc, items):
    for item in items: doc.add_paragraph(item, style='List Bullet')

def add_table(doc, headers, rows, widths=None, font_size=8.5):
    t=doc.add_table(rows=1, cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.style='Table Grid'; t.autofit=False
    set_repeat_table_header(t.rows[0])
    for i,h in enumerate(headers):
        c=t.rows[0].cells[i]; c.text=str(h); shade(c,'234D68'); c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER; set_cell_padding(c)
        for r in c.paragraphs[0].runs: r.font.name='Times New Roman'; r.font.size=Pt(font_size); r.bold=True; r.font.color.rgb=RGBColor(255,255,255)
    for ri,row in enumerate(rows):
        cells=t.add_row().cells
        for i,val in enumerate(row):
            cells[i].text=str(val); cells[i].vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP; set_cell_padding(cells[i])
            if ri%2: shade(cells[i],'F2F6F8')
            for p in cells[i].paragraphs:
                p.paragraph_format.space_after=Pt(0); p.paragraph_format.line_spacing=1.0
                for r in p.runs: r.font.name='Times New Roman'; r.font.size=Pt(font_size)
        if widths:
            for c,w in zip(cells,widths): c.width=Inches(w)
    if widths:
        for c,w in zip(t.rows[0].cells,widths): c.width=Inches(w)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t

def metrics_rows(obj):
    return [[label, money(obj[key]['metrics']['mae']), pct(obj[key]['metrics']['mape']), money(obj[key]['metrics']['rmse']), str(obj[key]['metrics']['testObservations'])] for key,label in MODELS]

def save(doc, name):
    path=OUT/name; doc.save(path); return path

# Preserve source workbook out of the evidence package; only monthly aggregates are packaged.
months=D['monthlyRevenue']
monthly_csv=EVID/'monthly_revenue_privacy_safe.csv'
with monthly_csv.open('w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['month','revenue_php','transaction_count','coverage','source_note'])
    for r in months:
        if r['revenue'] is not None: w.writerow([r['month'],f"{r['revenue']:.2f}",r.get('records',''),r.get('coverage','Records present'),r.get('notes','')])

# Reproducibility script accepts only the sanitized monthly aggregate file.
repro=EVID/'reproduce_from_monthly_csv.py'
repro.write_text('''from __future__ import annotations\nimport csv,json,sys\nfrom pathlib import Path\nHERE=Path(__file__).resolve().parent\nsys.path.insert(0,str(HERE/'source'))\nimport revenue_forecast\nsource=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'monthly_revenue_privacy_safe.csv'\nrows=[]\nwith source.open(newline='',encoding='utf-8-sig') as f:\n for row in csv.DictReader(f):\n  if row.get('month') and row.get('revenue_php') not in ('',None): rows.append({'date':row['month']+'-01','salesAmount':float(row['revenue_php'])})\nresult=revenue_forecast.forecast(rows,3,detailed_diagnostics=True)\nprint(json.dumps({'predictionTarget':result['predictionTarget'],'historicalStartDate':result['historicalStartDate'],'historicalEndDate':result['historicalEndDate'],'trainingObservationCount':result['trainingObservationCount'],'oneStepEvaluation':result['oneStepEvaluation'],'fixedOriginEvaluation':result['modelComparisons'],'futureForecast':result['forecastMonthlyRevenue'],'modelConfig':result['modelConfig'],'runtimeVersions':result['runtimeVersions']},indent=2))\n''',encoding='utf-8')
source_dir=EVID/'source'; source_dir.mkdir(parents=True,exist_ok=True)
for rel in ['Backend/python/revenue_forecast.py','Backend/python/forecast.py']:
    shutil.copy2(ROOT/rel,source_dir/Path(rel).name)
(EVID/'reproduction-requirements.txt').write_text('numpy==2.5.3\nxgboost==3.4.1\n',encoding='utf-8')

# Forecasting verification report.
doc=make_doc('Forecasting Verification Report','JACDASH monthly revenue forecasting: reproducibility, evaluation, and limitations',compact=True)
doc.add_heading('Executive finding',1)
add_p(doc,'The local workbook replay was reproduced on 1 December 2026 from the cleaned workbook identified by SHA-256 '+D['sha256']+'. It validated 222 included transactions and reconciled transaction and Monthly Revenue totals to ₱12,425,321.50. The corrected evaluator runs XGBoost on valid lag rows across observed contiguous segments and separates expanding one-step evaluation from fixed-origin recursive horizons. These results are exploratory; the sample is sparse and the dashboard warning is warranted.')
add_p(doc,'Production dashboard access was also observed in a browser session: the deployed health endpoint returned HTTP 200 and the authenticated Admin Home rendered saved forecast history and charts. No new production import or forecast was run, because that would write to production. This report distinguishes the local workbook replay from the previously saved live run.')
doc.add_heading('Dataset review and preparation',1)
add_table(doc,['Measure','Verified value'],[
 ['Source workbook','JACDASH_Cleaned_Actual_Sales_2024_2026.xlsx (local source; not included in ZIP because it contains client and reference data)'],
 ['SHA-256',D['sha256']],['Included transactions',str(D['includedTransactions'])],['Excluded duplicate candidates / Review rows',f"{D['excludedPossibleDuplicates']} / {D['excludedReviewRows']}"],['Reference-document rows excluded',str(D['referenceDocumentRowsNotImported'])],['Cancellation rows excluded',str(D['excludedCancellationRows'])],['Observed monthly periods',f"{D['observedMonths']} ({D['observedPeriodStart']} to {D['observedPeriodEnd']})"],['Reconciled revenue',money(D['transactionRevenueTotal'])],['Interior unreported months',', '.join(D['interiorUnreportedMonths'])]
],widths=[2.1,5.7],font_size=8)
doc.add_heading('Workbook worksheet roles and flagged rows',2)
sheet_rows={r['name']:r['nonemptyRows'] for r in D['worksheets']}
add_table(doc,['Worksheet','Nonempty rows','Use in this review'],[
 ['Overview',sheet_rows.get('Overview','—'),'Workbook summary; not source transactions.'],
 ['Clean Sales Records',sheet_rows.get('Clean Sales Records','—'),'Primary transaction source; included rows supply the transaction reconciliation.'],
 ['Monthly Revenue',sheet_rows.get('Monthly Revenue','—'),'Model month-level inputs; each reported total/count is reconciled to Included transaction rows.'],
 ['Reference Documents',sheet_rows.get('Reference Documents','—'),'Supporting documents only; excluded as duplicate sales input.'],
 ['Review Flags',sheet_rows.get('Review Flags','—'),'Data quality labels; two unresolved rows excluded.'],
 ['Excluded Cancellations',sheet_rows.get('Excluded Cancellations','—'),'Cancellation records excluded from sales totals.']
],widths=[1.55,1.0,5.25],font_size=7.3)
add_p(doc,'Two Review rows remain unresolved and excluded: one has a missing or invalid date and unavailable quantity; the other has a missing or invalid date and unknown Government/Private classification. These flagged rows require source-owner resolution before operational import. The 83 reference rows and six cancellation rows were not added as sales. Missing calendar months remain unknown, not zero. The workbook notes possible partial-period coverage. Quantity is not the forecast target; the model uses monthly Sales Amount totals in PHP.')
doc.add_heading('Observed monthly revenue series',2)
add_table(doc,['Month','Revenue PHP','Included rows'],[[r['month'],money(r['revenue']),str(r.get('records','—'))] for r in months if r['revenue'] is not None],font_size=7.8)
doc.add_heading('Corrected folds and previous one-row result',1)
add_p(doc,'For the corrected expanding one-step evaluation, May, June, and July 2026 use six, seven, and eight actual supervised lag examples, respectively. A model is fitted separately at each one-step fold, the actual target is revealed only for the next fold, and lag windows are constructed only inside contiguous observed segments. Usable training examples also come from February–July 2024 and July–November 2025; no lag crosses a gap. The eight-month January–August 2026 tail provides five lag examples by its end, and the complete segmented history yields ten valid lag rows for the final future fit.')
doc.add_heading('Exact expanding-fold training rows',2)
feature_rows=list(csv.DictReader((ROOT/'docs/appendix-e/evidence/may_july_xgboost_training_features.csv').open(encoding='utf-8-sig')))
feature_table=[]
for r in feature_rows:
    v='('+', '.join(f"{float(r[k]):.6f}" for k in ['time_index','month_sin','month_cos','lag_1','lag_2','lag_3','mean_lag_3'])+')'
    feature_table.append([r['evaluation_target_month'],f"{r['training_target_month']} ({money(r['training_target_revenue_php'])})",r['input_months'],v])
add_table(doc,['Evaluation target','Training target (actual PHP)','Lag input months','Features (time, sin, cos, lag1, lag2, lag3, 3-month mean)'],feature_table,widths=[.9,1.45,1.95,2.85],font_size=6.8)
add_p(doc,'The older behavior recorded in the prior audit called a fixed-origin block “chronological walk-forward” and used only the latest four-month tail. Three lags therefore left one supervised row. A one-row XGBoost reconstruction under the current XGBoost 3.4.1 and recorded configuration predicted that sole target (₱708,755); its 30 trees had no split and a single zero-valued leaf each. A one-row Random Forest bootstrap has the same sole target, and the Naive baseline repeats April. This explains the coincident values without invoking cache or fallback. The diagnostic is a reconstruction using the current library, not a binary-level proof of the older deployed run. In the corrected fixed-origin model, the three future recursive predictions also happened to match at ₱680,036.75 because each month traversed the same leaves; it is a separate phenomenon.')
doc.add_heading('May–July one-step results',1)
one=F['oneStepMayToJuly']['xgboost']['predictions']
add_table(doc,['Test month','Actual PHP','XGBoost prediction PHP','Absolute error PHP','Absolute % error'],[[r['period'],money(r['actualRevenue']),money(r['predictedRevenue']),money(r['absoluteError']),pct(r['absolutePercentageError'])] for r in one],font_size=8)
add_p(doc,'Independent recalculation from those three predictions gives XGBoost MAE '+money(F['oneStepMayToJuly']['xgboost']['metrics']['mae'])+', MAPE '+pct(F['oneStepMayToJuly']['xgboost']['metrics']['mape'])+', and RMSE '+money(F['oneStepMayToJuly']['xgboost']['metrics']['rmse'])+'. These are expanding one-step metrics, not the fixed-origin three-month results.')
doc.add_heading('Five-method comparison',1)
doc.add_paragraph('Expanding one-step evaluation, all seven eligible targets: June and July 2024; November 2025; and May through August 2026.')
add_table(doc,['Method','MAE PHP','MAPE','RMSE PHP','n'],metrics_rows(F['oneStepEvaluation']['models']),font_size=8)
doc.add_paragraph('May–July one-step subset, same three targets for each method:')
add_table(doc,['Method','MAE PHP','MAPE','RMSE PHP','n'],metrics_rows(F['oneStepMayToJuly']),font_size=8)
add_p(doc,'Ranking depends on metric and evaluation window. XGBoost has the lowest three metrics in the three-target May–July one-step subset, but this is only three observations. Across seven one-step months, XGBoost has the lowest MAE, Linear Regression the lowest MAPE, and Random Forest the lowest RMSE. These results do not support general XGBoost superiority. MAPE is especially sensitive when actual monthly revenue is small: November 2025 actual was ₱73,550 and August 2026 was ₱37,252, producing very large relative errors.')
doc.add_heading('Fixed-origin horizon comparisons',1)
rows=[]
for h in ('1','2','3'):
 for m,label in MODELS:
  rec=F['horizonEvaluationCoverage'][h]['models'][m]; met=rec['metrics']
  rows.append([h,label,rec['foldCount'],', '.join(rec['testPeriods']),money(met['mae']),pct(met['mape']),money(met['rmse'])])
add_table(doc,['Horizon','Method','Folds','Test months','MAE PHP','MAPE','RMSE PHP'],rows,font_size=7.4)
add_p(doc,'Three-month fixed-origin evaluation has one fold at April 2026. Naive has the lowest MAE (₱550,441.67) and MAPE (31.81%); Random Forest has the lowest RMSE (₱816,600.76). XGBoost is not best on any of those three fixed-origin metrics. One-month holdout has four folds; two-month holdout has two folds; both evaluate May–August 2026 and are too small to establish reliable performance. These horizons answer a different question from the expanding one-step evaluation.')
doc.add_heading('Individual XGBoost errors by fixed-origin lead',2)
horizon_rows=list(csv.DictReader((EVID/'fixed_origin_horizons_1_to_3_predictions_2026-12-01.csv').open(encoding='utf-8-sig')))
xgb_leads=[r for r in horizon_rows if r['method']=='xgboost' and r['horizon'] in {'1','2'}]
add_table(doc,['Horizon','Origin','Target','Lead','Actual PHP','Prediction PHP','Abs. error PHP','Abs. % error'],[[r['horizon'],r['originPeriod'],r['targetPeriod'],r['leadMonth'],money(r['actualRevenue']),money(r['predictedRevenue']),money(r['absoluteError']),pct(r['absolutePercentageError'])] for r in xgb_leads],font_size=7.1)
add_p(doc,'Across all three tested horizons, 55 model/target rows were recalculated from the individual predictions; all 15 combinations of horizon and model reproduced the reported MAE, MAPE, and RMSE. The complete lead-level prediction/error CSV is included in the evidence package.')
doc.add_heading('Individual fixed-origin three-month predictions',1)
rows=[]
for m,label in MODELS:
 for r in F['fixedOrigin']['models'][m]['predictions']:
  rows.append([label,r['period'],money(r['actualRevenue']),money(r['predictedRevenue']),money(r['absoluteError']),pct(r['absolutePercentageError'])])
add_table(doc,['Method','Month','Actual PHP','Prediction PHP','Abs. error PHP','Abs. % error'],rows,font_size=7.5)
doc.add_heading('Features, configuration, and limitations',1)
add_p(doc,'Seven model features are time index, calendar-month sine, calendar-month cosine, lag-1, lag-2, lag-3 revenue, and three-month mean of those lags. Forecast context requires at least four consecutive observed months; at the threshold this yields only one training example, so the minimum permits an attempt rather than evidence of reliability. XGBoost uses 30 estimators, depth 1, learning rate 0.03, min_child_weight 1, subsample 1.0, colsample_bytree 1.0, L2 lambda 10, alpha 0, seed 42, one worker, hist tree method, squared-error objective. Small shallow trees and L2 regularization are described in code as intentional for small data; no tuning record proves these values are optimal or proves when each was selected relative to held-out observations. The audit does not support a stronger claim about parameter-selection chronology.')
add_p(doc,'Linear Regression uses seven predictors with very few training rows; in small folds it is underdetermined or unstable and produced extreme values. Negative estimates are clipped to zero, preventing impossible negative revenue while concealing the negative magnitude and creating a floor effect. Predictions for small values and partial reporting months should be interpreted cautiously.')
doc.add_heading('Future projection, kept separate from evaluation',1)
add_table(doc,['Forecast month','Local workbook-only XGBoost projection'],[[r['period'],money(r['forecastRevenue'])] for r in F['futureForecast']],font_size=9)
add_p(doc,'These September–November 2026 values are generated from the workbook-only local replay using the latest observed context through August 2026. They are not outcomes and are not the same as saved production runs. The dashboard displays the prominent warning that estimates may differ significantly and are supplementary planning information only.')
doc.add_heading('Independent metrics and reproducibility',1)
add_p(doc,'The audit independently recomputes MAE, MAPE, and RMSE from prediction rows; all reported scores match after rounding. The sanitized ZIP contains monthly aggregates, all 1/2/3-month prediction/error rows, features, tree diagnostics, source, scripts, versions, and workbook SHA-256. It excludes transaction-level client and reference data.')
add_p(doc,'Reproduce from the extracted ZIP: install reproduction-requirements.txt, then run `python reproduce_from_monthly_csv.py`. This reproduces time-series forecasts and metrics from reported monthly totals, not workbook row classification or ingestion.')
save(doc,'FORECASTING_VERIFICATION_REPORT.docx')

# System testing report.
doc=make_doc('System Testing Report','Local automated verification and limited live read-only browser checks',compact=True)
doc.add_heading('Verification summary',1)
add_p(doc,'The project at Git commit 6336ba94ac4cc549161f4dfafe8ecbd28b6f6080 was verified locally on 1 December 2026. No application source, database schema, production record, or deployment setting was changed in this work. The local suites and build passed. The Vite build retains an advisory that a JavaScript bundle exceeds 500 kB.')
add_table(doc,['Layer/check','Command or evidence','Result','What it establishes'],[
 ['Frontend unit','Frontend: npm run test:unit','21 passed, 0 failed','API parsing/config, recovery redirect logic, enum parity/order archive, forecast response parsing'],
 ['TypeScript','Frontend: npm run typecheck','Passed','Static type check only'],
 ['Production build','Frontend: npm run build','Passed; >500 kB chunk advisory','Vite production bundle compiles; not an end-to-end test'],
 ['Python forecast regression','Backend\\python: ..\\.venv\\Scripts\\python.exe -m unittest -v test_revenue_forecast test_forecast','25 passed, 0 failed (10 revenue + 15 medicine quantity cases)','Unit/regression logic only'],
 ['PHP syntax','php -l Backend/php/index.php, forecast-sales.php, order-status.php','3 files clean','Syntax only'],
 ['PHP order status regression','php Backend/php/tests/order-status.test.php','14 assertions passed','PHP/frontend status list parity and invalid value rejection'],
 ['Workbook replay','Backend/.venv/Scripts/python.exe Backend/python/reproduce_revenue_forecast_audit.py <cleaned workbook> --horizon 3 --output <audit JSON>','Passed; 222 included records; PHP 12,425,321.50 reconciled','Local workbook parser, aggregate audit, Python forecast and CLI smoke; no Supabase write'],
 ['Live health endpoint','Browser to https://thesis-9pft.onrender.com/api/healthz','HTTP 200 JSON after Render wake-up','Service eventually reachable; does not prove forecast write path'],
 ['Live dashboard retrieval','Authenticated existing admin browser session at jacdash.pages.dev/admin; screenshots dated 2026-12-01','Saved run/history/chart rendered after reload','Read-only rendering/retrieval observed; no new forecast run initiated']
],font_size=7.5)
doc.add_heading('Live service and “Failed to fetch” investigation',1)
add_p(doc,'Production frontend configuration points to the Render API, and the inspected PHP CORS allowlist includes the deployed Cloudflare Pages origin. The dashboard later fetched and rendered saved run history in the existing authenticated browser session, which demonstrates that browser-to-API data loading was working at that time. A direct health check first showed Render’s service-waking response and later returned HTTP 200 JSON. This supports cold-start delay as a plausible cause of an intermittent fetch failure; no browser network log was captured at the exact failure, so the prior incident cannot be conclusively assigned to cold start alone. No CORS or URL code change was justified by the evidence.')
add_p(doc,'The local command-line environment could not resolve the external Render host during an earlier attempt (DNS name resolution error); the browser subsequently reached the service. Supabase secrets were not printed. PHP server logs, a fresh authenticated POST /api/admin/forecasts/run, fresh Supabase writes, and cross-origin preflight details were not independently captured in this session.')
doc.add_heading('Production write-path boundaries',1)
add_p(doc,'No import, forecast creation, or database write was triggered against production. Accordingly, the following were NOT VERIFIED end to end in production: new import persistence and duplicate prevention, paid-and-delivered source selection, fresh forecast POST through PHP to Python, forecast_runs/forecast_results inserts, and retrieval of that newly generated run. Existing saved runs rendered in the dashboard; this is read-only evidence and is not represented as a fresh run.')
doc.add_heading('Original 78 functional cases and later status',1)
add_p(doc,'Preserve the original November 23, 2026 summary exactly as recorded: 78 total, 73 passed, 2 failed, 3 blocked. The available case-level retest record identifies JAC-TC07.2 as historically failed and ready for a manual retest with corrected status options, while JAC-TC12.2 password reset also remains not verified end to end; the three blocked case IDs were not supplied. No evidence supports changing Table 5 to 78 passed. Local regression tests are not substitute retests for email delivery, Supabase writes, or the 78 manual workflows.')
add_table(doc,['Case / area','Historical result','Current evidence','Current retest status'],[
 ['JAC-TC07.2 order status update','Failed','Six enum values parity tests pass; live authenticated save/reload not run','Not Verified; manual test pending'],
 ['JAC-TC12.2 password reset link','Failed','Redirect helper assertions pass; no real recovery email/token tested','Not Verified'],
 ['Three blocked cases','Blocked (aggregate only)','Original case IDs and steps unavailable','Not Verified; need original test ledger'],
 ['Other functional cases','Original aggregate 73 passed; case map unavailable','No full manual rerun conducted','Historical result preserved; no retest claim']
],font_size=8)
doc.add_heading('Thesis reporting recommendation',1)
add_p(doc,'Keep the original test summary at 73/78 passed (with 2 failed and 3 blocked). Report 1 December local automation separately: 21 frontend tests, 25 Python tests, 14 PHP assertions, PHP syntax, TypeScript, Vite build, and workbook reproduction passed as listed above. Do not roll these counts into functional acceptance totals. Revise the manuscript statements on PDF pages 137–143 that assert all 78 passed and claim all five outstanding cases were manually retested; those statements conflict with the available retest evidence.')
add_p(doc,'Evidence references: actual-test-execution-2026-12-01.log; workbook-reproduction-2026-12-01.log; docs/functional-test-retest-2026-11-25.md; seven genuine screenshots in SCREENSHOTS/.',style='Caption')
save(doc,'SYSTEM_TESTING_REPORT.docx')

# Revision guide. Ten workstreams are sourced from the ten numbered task areas in the supplied defense prompt.
comments=[
('1','Chapter 2, Research Design and Forecasting Methodology; latest PDF pp. 64–66','Exact current text on p. 65: “The forecasting dataset consisted of 222 included sales transactions aggregated into 19 monthly revenue observations from 2024 to 2026. Missing calendar months were retained as unavailable rather than assigned zero revenue.” It also states that May–July folds contain six, seven, and eight training examples.','KEEP the corrected counts; ADD the gap-safe feature construction and distinguish the previous one-row fixed-origin diagnostic from corrected folds.','Monthly revenue totals are used only when reported. Lag examples are created within each contiguous observed segment. The expanding one-step folds for May, June, and July 2026 contain six, seven, and eight training examples, respectively. The earlier evaluation used only the latest four-month segment, producing one lagged training row; it was a fixed-origin evaluation mislabeled as walk-forward. The corrected procedure adds eligible lag examples from earlier observed segments without bridging missing months.','Audit JSON, feature CSV, local replay log. No RRL citation is inherently required for these project-specific methods; retain existing method citations.','ADD AFTER; status: evidence verified, manuscript insertion pending.'),
('2','Chapter 3, Forecasting Evaluation / Discussion / Findings; latest PDF pp. 65–66 and results section','Existing method paragraph says five models share folds and uses MAE/MAPE/RMSE; latest results must report both distinct metrics sets.','ADD a two-table comparison and explain score variation without selecting a universal winner.','In the May–July 2026 expanding one-step subset (n=3), XGBoost recorded MAE ₱548,880.94, MAPE 32.85%, and RMSE ₱822,748.11. Across seven one-step observations, XGBoost recorded MAE ₱717,311.84, MAPE 694.84%, and RMSE ₱843,021.75. XGBoost led all metrics only in the three-month subset; across seven observations, it led MAE, Linear Regression led MAPE, and Random Forest led RMSE. These small samples do not establish general superiority.','Five-method tables in Forecasting Verification Report and audit JSON. Retain citations for definitions/background, not as support for these results.','ADD; values verified locally.'),
('3','Chapter 3, forecasting evaluation design and three-month projection discussion; pp. 65–66','The manuscript discusses walk-forward and fixed origin but should identify a one-fold three-month holdout and baseline result.','ADD a separate fixed-origin table and distinction.','For a fixed-origin evaluation at April 2026, the three-month actual targets were May through July 2026. Naïve forecasting achieved the lowest MAE (₱550,441.67) and MAPE (31.81%), while Random Forest achieved the lowest RMSE (₱816,600.76). This comparison consists of one evaluation fold and three target months; it is exploratory and does not establish reliable future performance.','Horizon comparison table in report; CSV includes 1/2/3-month forecasts. Cite any general validation methodology already present.','ADD; computation verified locally; not a production POST.'),
('4','Chapter 3, model comparison explanation; supporting technical discussion may be placed in Appendix E','No currently confirmed latest paragraph fully documents the old identical output.','ADD concise mechanism and bound historical claims.','The repeated ₱708,755 output is consistent with the previous implementation’s single-row training set: XGBoost and the one-row bootstrap forest can only reproduce that target, while the Naïve baseline repeats the last actual. A one-row diagnostic replay under the current recorded XGBoost version produced 30 unsplit zero-leaf trees. This reconstruction explains the mechanism but does not independently establish the exact binary or state of every earlier deployed run.','Legacy diagnostic fields in dated audit JSON; old source/version provenance not fully available. No RRL citation needed.','ADD with qualified wording; diagnostic verified as reconstruction.'),
('5','Chapter 2 methodology and Appendix E','The latest manuscript has model details but needs explicit tuning provenance and Linear Regression limitations.','ADD hyperparameters, feature list, metric calculation, and limitation paragraph.','The XGBoost configuration used 30 estimators, maximum depth 1, learning rate 0.03, L2 regularization 10, and random seed 42. The implementation describes shallow trees and regularization as choices for a small dataset; no tuning log establishes that these settings are optimal or confirms that parameter selection preceded all held-out evaluations. Linear Regression used seven predictors with few observations, making some fits underdetermined or unstable; clipping negative estimates to zero prevents negative revenue values but can introduce a zero-floor effect.','Source code, runtime versions, feature file, test logs. Keep methodological citations already supporting model and metric definitions.','ADD; parameters/config verified, rationale/selection chronology not verified.'),
('6','Chapter 3, system integration / operational testing','Exact sentence on latest manuscript p. 137: “As presented in Table 5, all 78 functional test cases passed, with no failed, blocked, or untested cases recorded in the updated testing results.”','REPLACE the all-passed statements with the actual preserved original summary and later local checks separately.','The initial functional-test record reported 78 cases: 73 passed, 2 failed, and 3 blocked. Local regression tests conducted on 1 December 2026 passed, but they did not constitute a complete authenticated manual retest of all functional workflows. JAC-TC07.2 and JAC-TC12.2 remain not verified end to end, and the three blocked case IDs were unavailable.','Functional retest record, current unit outputs, genuine dashboard/health screenshots. No citation to unrelated RRL.','REPLACE; original aggregate preserved, later tests documented.'),
('7','Chapter 3, testing tables and Appendix D; latest PDF pp. 139–143','Exact sentence on p. 141: “The updated results indicate that all 78 documented functional test cases passed following corrective actions and regression testing.” The available retest record preserves two failed and three blocked cases as not verified.','REPLACE Table 5 / defect text only after reconciling all 78 case-level records; until then preserve original row and add separate local-check table.','As of 1 December 2026, 21 frontend unit tests, 25 Python tests, 14 PHP order-status assertions, three PHP syntax checks, the TypeScript check, Vite build, and local workbook replay passed. These automated and build checks do not change the original functional-test totals and do not prove the end-to-end email, order-write, or newly persisted forecast flows.','actual-test-execution-2026-12-01.log and Appendix D case-level records still needed.','ADD separate retest note; status: automated checks verified, manual case retest pending.'),
('8','Chapter 3, requirement traceability and findings; latest PDF pp. 89–90, 139–143','Table 2 exact requirements: FR-01 “Maintain a categorized medicine catalog with relevant product attributes”; FR-06 “Generate sales and collection summaries”; FR-07 “Display an operational overview of orders, deliveries, and collections”; FR-09 “Record medicine brand information relevant to institutional orders.” Later text calls these partial or not fully verified.','KEEP limitations and clarify evidence, consequence, manual fallback, and next action.','The inventory stores core medicine details, price, stock, availability, image, and expiry, but its current medicine data contract has no dedicated category or brand field. Sales and payment records are available in the system, but a consolidated sales/collections report and complete order/delivery/collection overview with export/print was not demonstrated. Until approved categories, brands, and report definitions are supplied, staff must rely on the existing transaction/monthly-revenue workbook and supporting invoice records for those classifications and summaries; this leaves manual reconciliation and product-identification work outside the application. Before expanding the system, obtain a verified product catalogue and stakeholder-approved definitions for sales, collections, periods, and operational indicators, then add requirements tests and implementation.','Frontend Medicine type and operations/dashboard code; Table 2 p. 89–90; partial status and unavailable official catalog discussion p. 139–143.','KEEP and ADD. Exact implementation limits inspected; stakeholder acceptance not obtained.'),
('9','Chapter 2, Ethical Considerations and data gathering; Appendix research chronology','No ethics-office determination, application receipt, organizational permission letter, recruitment log, consent forms, or interview records were located in the reviewed project evidence.','ADD a factual status paragraph; do not assert approval.','Ethics and organizational-permission documentation was not available for independent review during this verification. Dates for ethics review, organizational authorization, participant recruitment, interviews, survey distribution, and UAT administration remain unverified. Before final submission, the researchers should confirm applicable institutional requirements and document any required approval or exemption and permission.','Editable Ethics Chronology lists each item as UNVERIFIED. Manuscript’s six interviews/15 UAT responses are reported claims, not independently validated by raw records here.','ADD only after adviser/ethics-office review; no approval claim.'),
('10','Abstract, Chapters 2–4, Tables of Contents / Lists, Appendix references','Current manuscript includes stale 78-passed statements, incomplete model-ranking nuance, and existing appendix references/page numbers that may change after revisions.','REVISE targeted claims; refresh generated lists/page numbering after you insert approved text.','Forecast comparisons are exploratory because the holdout sets contain few observations and the reported history includes unreported months and potentially partial periods. The system provides revenue estimates for planning support; it is not evidence of established operational accuracy or improved business outcomes.','Forecasting and system reports; exact edits remain author-controlled.','Package prepared; manuscript deliberately not modified.'),
]

doc=make_doc('Final Revision Guide','Copy-ready thesis revisions mapped to ten technical workstreams in the supplied defense brief',compact=True)
doc.add_heading('How to use this guide',1)
add_p(doc,'The latest available manuscript was reviewed as the 228-page PDF “(THESCS2) IAC2 Group 4 - Manuscript (1).pdf” from Downloads, last modified 27 November 2026. It was not edited. The supplied defense brief does not contain the adviser’s verbatim ten comments as a separate source. The ten entries below therefore map to its ten numbered technical workstreams, not a claim that these are exact quotations from Ma’am Divine. Please compare them to her original comment sheet before inserting. PDF page numbers below refer to that reviewed PDF and may change in Word after revisions.')
for num,loc,existing,action,new,evidence,status in comments:
    doc.add_heading(f'Workstream {num}: {loc}',1)
    add_p(doc,'Existing wording / state: '+existing,bold_lead='Existing wording / state:')
    add_p(doc,'Action: '+action,bold_lead='Action:')
    p=doc.add_paragraph(); p.add_run('Copy-ready text: ').bold=True; p.add_run(new)
    add_p(doc,'Supporting evidence: '+evidence,bold_lead='Supporting evidence:')
    add_p(doc,'Status: '+status,bold_lead='Status:')
doc.add_heading('Additional manuscript alignment and cleanup',1)
add_bullets(doc,[
 'Abstract: qualify the model comparison, distinguish one-step from fixed-origin three-month results, and avoid claiming XGBoost is generally superior.',
 'Chapter 2: retain the documented mixed-methods design and explain the actual chronological segments, feature construction, missing-period handling, model configuration, and limited training context.',
 'Chapter 3: keep requirement results, functional test outcomes, and forecasting accuracy as distinct evidence categories. Correct the 78-pass claim; the current evidence does not support it.',
 'Chapter 4: recommendations should prioritize stakeholder-confirmed medicine classification/brand fields, report requirements, sufficient and consistently reported monthly sales, and manual retesting.',
 'After insertion: update Table of Contents, List of Tables, List of Figures, Appendix cross-references, and page numbers. Recheck all citations and references. No figures or stakeholder statements should be invented.'
])
doc.add_heading('Important limitation on adviser-comment traceability',1)
add_p(doc,'The available prompt identifies ten revision workstreams but not the exact ten adviser comments. The separate compliance matrix labels these as workstreams and records the mismatch. Provide the signed/commented adviser document to make a verbatim line-by-line compliance map. This guide is usable as a technical revision draft but is not evidence that the adviser accepted the corrections.')
save(doc,'FINAL_REVISION_GUIDE.docx')

# Adviser compliance matrix as a separate quick reference.
doc=make_doc('Adviser Compliance Matrix','Ten workstreams extracted from the supplied defense-revision prompt',compact=True)
add_p(doc,'Source caveat: no separate verbatim adviser-comment sheet was available. The ten rows map to the ten workstreams in the supplied user prompt; they must not be represented as exact adviser wording until reconciled with the original comments.')
matrix=[]
for num,loc,existing,action,new,evidence,status in comments:
    summary={'1':'Correct data/fold wording','2':'Report one-step results','3':'Report fixed-origin horizons','4':'Explain repeated predictions','5':'Document reproducibility and limitations','6':'Verify integration / fetch defect','7':'Retest evidence and case totals','8':'Trace incomplete requirements','9':'Document ethics status','10':'Prepare aligned manuscript revisions'}[num]
    matrix.append([num,summary,loc,action.split('.')[0],status.split(';')[0],evidence[:125]])
add_table(doc,['No.','Workstream','Manuscript location','Action','Status','Evidence'],matrix,font_size=7.2)
add_p(doc,'No manuscript, code, database, or deployment modifications were made for this revision package. Supporting text is proposed for author insertion after adviser and ethics review.')
save(doc,'ADVISER_COMPLIANCE_MATRIX.docx')

# Ethics chronology.
doc=make_doc('Research Ethics and Data-Gathering Chronology','Editable evidence register; unavailable dates are intentionally marked UNVERIFIED',compact=False)
add_p(doc,'No ethics approval, exemption determination, company permission letter, recruitment record, signed consent forms, interview transcripts, original survey exports, or UAT logs were found in the reviewed project documents. The latest manuscript reports interviews with six participants and 15 UAT responses with consent, but those underlying records were not available here for independent verification. No approval or signature is inferred.')
rows=[
 ['Ethics application/submission','UNVERIFIED','No submission receipt or dated application located.'],
 ['Institutional ethics determination (approval/exemption/other)','UNVERIFIED','No committee determination or approval letter located. Do not claim approval.'],
 ['Organizational/company permission','UNVERIFIED','No dated permission letter located.'],
 ['Participant recruitment','UNVERIFIED','Manuscript reports six interview participants and 15 UAT respondents; recruitment dates/logs not located.'],
 ['Interviews','UNVERIFIED','Manuscript reports four employees plus two other stakeholders; interview dates/consent records/transcripts unavailable for review.'],
 ['Survey distribution','UNVERIFIED','Manuscript reports 15 UAT responses; distribution date and raw export not located.'],
 ['User acceptance testing','UNVERIFIED as activity date','The thesis reports UAT results; dated original UAT execution records were not available.'],
 ['Functional test cycle','2026-11-23, per preserved test record','Aggregate original results: 78 total, 73 pass, 2 fail, 3 blocked. This is software testing, not ethics approval.'],
 ['Local technical verification','2026-12-01','Commands and results recorded in actual-test-execution-2026-12-01.log. Not participant research.'],
 ['Live dashboard read-only observation','2026-12-01','Genuine screenshots show existing authenticated dashboard data and API health. No production write or participant activity.']]
add_table(doc,['Activity','Date/status','Evidence and qualification'],rows,widths=[2.0,1.6,3.7],font_size=8.3)
doc.add_heading('Proposed Chapter 2 wording (use only after university guidance)',1)
add_p(doc,'The available project records reviewed for this technical revision did not include an institutional ethics determination or dated organizational permission. The researchers should confirm with the university ethics office whether the interviews, survey, and user-acceptance activities required prior review, exemption, or other authorization, and should report the determination and dates supported by official records. Participant consent and data-handling procedures should be described only to the extent documented by the approved study materials and retained records.')
doc.add_heading('Questions for the university ethics office',1)
add_bullets(doc,[
 'Did the project require prospective ethics review, exemption, or another determination before interviews, surveys, or UAT?',
 'If review was required, can the office advise how to document activities that may have begun before a determination? Do not imply retrospective approval.',
 'Which organizational permission and participant consent records must be retained or included in the thesis appendices?',
 'Can the thesis report the stated six interview participants and 15 UAT responses, and what anonymization or data-retention conditions apply?',
 'Do company sales records that include client names, invoices, and amounts require a separate data-use authorization or additional de-identification?'
])
add_p(doc,'Researcher completion fields (do not sign until verified): Ethics office/contact ____________________  Determination/reference no. ____________________  Date ____________________  Organizational permission reference ____________________.')
save(doc,'ETHICS_CHRONOLOGY.docx')

# Stakeholder acknowledgement form with blank editable fields only.
doc=make_doc('Stakeholder Review and Acknowledgment','Editable review form — no approval, acceptance, or signature is asserted',compact=False)
doc.add_heading('Purpose',1)
add_p(doc,'This form allows an authorized JacDASH Asia Corp. stakeholder to review the documented functional-requirement gaps and proposed next actions. It is not a statement that the stakeholder has reviewed or approved anything. Complete it only through the organization’s authorized process and subject to university ethics/data-use requirements.')
doc.add_heading('Items for stakeholder review',1)
add_table(doc,['Requirement','Observed limitation to review','Stakeholder correction / decision'],[
 ['FR-01 Medicine classification','Medicine application contract has no dedicated category/classification field. Confirm categories and whether classification is required.','________________________________________________________'],
 ['FR-06 Sales and collection summaries','No completed general-purpose summary/report and export workflow was demonstrated. Define period, measures, and access rules.','________________________________________________________'],
 ['FR-07 Operational overview','Current views expose some records but a consolidated orders/deliveries/collections report was not verified. Specify required indicators.','________________________________________________________'],
 ['FR-09 Brand information','No dedicated brand field was demonstrated. Confirm product brand source and validation responsibility.','________________________________________________________'],
 ['Sales dataset coverage','Some months are unreported and some periods may be partial. Confirm completeness/meaning before operational decisions.','________________________________________________________']
],font_size=8.2)
doc.add_heading('Stakeholder determination',1)
for line in ['Review status (select):  ☐ Reviewed  ☐ Needs correction  ☐ Not reviewed','Comments / required changes: ______________________________________________________________','__________________________________________________________________________________________','Name and role: __________________________________________________________________________','Organization: ___________________________________________________________________________','Signature: ______________________________________________   Date: _________________________','Optional contact/authorization reference: ____________________________________________________']:
    add_p(doc,line)
add_p(doc,'The signature confirms only the review described above, if actually performed. It does not replace institutional ethics review, company authorization, or approval to publish confidential data.')
save(doc,'STAKEHOLDER_ACKNOWLEDGMENT.docx')

# Extract privacy-safe prediction CSVs from the new audit.
for name, key in [('one_step_predictions_2026-12-01.csv','oneStepEvaluation'),('fixed_origin_predictions_2026-12-01.csv','fixedOrigin')]:
    obj=F[key]
    rows=[]
    if key=='oneStepEvaluation':
        for m,label in MODELS:
            for r in obj['models'][m]['predictions']:
                rows.append([label,r['originPeriod'],r['period'],1,r['actualRevenue'],r['predictedRevenue'],r['absoluteError'],r['absolutePercentageError']])
    else:
        for m,label in MODELS:
            for r in obj['models'][m]['predictions']:
                rows.append([label,r['originPeriod'],r['period'],r['horizon'],r['actualRevenue'],r['predictedRevenue'],r['absoluteError'],r['absolutePercentageError']])
    with (EVID/name).open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f); w.writerow(['method','origin_month','target_month','lead_months','actual_revenue_php','predicted_revenue_php','absolute_error_php','absolute_percentage_error']); w.writerows(rows)

# system testing report generated above; package scripts and sources.
forecast_zip=OUT/'FORECASTING_EVIDENCE_PACKAGE.zip'
with zipfile.ZipFile(forecast_zip,'w',zipfile.ZIP_DEFLATED) as z:
    files=[monthly_csv, repro, EVID/'reproduction-requirements.txt',AUDIT_PATH,EVID/'one_step_predictions_2026-12-01.csv',EVID/'fixed_origin_predictions_2026-12-01.csv',EVID/'fixed_origin_horizons_1_to_3_predictions_2026-12-01.csv',EVID/'fixed_origin_horizons_1_to_3_summary_2026-12-01.json',EVID/'reproduce_horizon_predictions.py',EVID/'workbook-reproduction-2026-12-01.log']
    for rel in ['Backend/python/revenue_forecast.py','Backend/python/forecast.py','Backend/python/reproduce_revenue_forecast_audit.py','Backend/python/sales_report.py','Backend/python/test_revenue_forecast.py','Backend/python/test_forecast.py','Backend/python/requirements.txt','docs/appendix-e/evidence/may_july_xgboost_training_features.csv','docs/appendix-e/evidence/one_step_predictions.csv','docs/appendix-e/evidence/fixed_origin_predictions_horizons_1_to_3.csv','docs/appendix-e/evidence/appendix_e_results.json']:
        p=ROOT/rel
        if p.exists(): files.append(p)
    for p in files:
        if p.parent==source_dir: arc='forecasting-evidence/source/'+p.name
        else: arc='forecasting-evidence/'+p.name
        z.write(p, arc)
    z.writestr('forecasting-evidence/README.txt',f'''Privacy-safe experiment package\n\nSource-workbook checksum: {D['sha256']}\nIncluded workbook transactions: {D['includedTransactions']}\nObserved revenue: {D['observedMonths']} monthly periods, {D['observedPeriodStart']} through {D['observedPeriodEnd']}\nReconciled workbook revenue: PHP {D['transactionRevenueTotal']:.2f}\n\nThe transaction-level workbook is intentionally not included: it contains client names and invoice references. monthly_revenue_privacy_safe.csv preserves only reported month, aggregated revenue, transaction count, and coverage. Unreported calendar months are omitted rather than filled with zero. This reproduces the time-series computation but not transaction classification or original workbook parsing.\n\nExtract this ZIP anywhere, install reproduction-requirements.txt, then run from this folder: python reproduce_from_monthly_csv.py. The script imports the included source/revenue_forecast.py and reads the included aggregate CSV.\n\nThe audit and prediction CSVs were produced from the cleaned workbook on 2026-12-01 using Python 3.14.0, NumPy 2.5.3, XGBoost 3.4.1, openpyxl 3.1.5. Model configuration and diagnostics are included in the JSON. Do not interpret forecasts as verified business outcomes.\n''')

# System test evidence bundle includes source tests/logs and genuine browser captures.
sys_zip=OUT/'SYSTEM_TESTING_EVIDENCE.zip'
with zipfile.ZipFile(sys_zip,'w',zipfile.ZIP_DEFLATED) as z:
    files=[EVID/'actual-test-execution-2026-12-01.log',EVID/'frontend-unit-2026-12-01.log',EVID/'typecheck-2026-12-01.log',EVID/'build-2026-12-01.log',EVID/'python-tests-2026-12-01.log',EVID/'php-checks-2026-12-01.log',EVID/'workbook-reproduction-2026-12-01.log',AUDIT_PATH,OUT/'SYSTEM_TESTING_REPORT.docx',ROOT/'docs/functional-test-retest-2026-11-25.md']
    for rel in ['Frontend/src/lib/api-base.test.ts','Frontend/src/lib/auth-redirect.test.ts','Frontend/src/lib/order-status.test.ts','Frontend/src/lib/order-utils.test.ts','Frontend/src/lib/revenue-forecast-data.test.ts','Backend/php/tests/order-status.test.php','Backend/php/order-status.php','Backend/python/test_revenue_forecast.py','Backend/python/test_forecast.py']:
        p=ROOT/rel
        if p.exists(): files.append(p)
    for p in SCREEN.glob('*.png'): files.append(p)
    for p in files:
        if p.exists(): z.write(p,'system-test-evidence/'+p.name)
    z.writestr('system-test-evidence/PRODUCTION_READ_ONLY_NOTES.txt','Browser observation, 2026-12-01: Render /api/healthz returned HTTP 200 JSON after a service wake-up screen. Existing authenticated admin dashboard then loaded saved forecast history and chart data. No production import, forecast creation, database write, email workflow, or order update was initiated. Screenshots are genuine captures of the existing browser UI. They do not prove a fresh production run or all 78 functional cases. No private keys/passwords are included.')

# README.
readme='''# JacDASH Final Defense Revision Materials\n\nPrepared locally on 1 December 2026. The thesis manuscript was not modified. No production records, schema, or deployment settings were changed.\n\n## Files\n\n- `FINAL_REVISION_GUIDE.docx` — copy-ready revision text, exact latest-manuscript PDF page references where available, existing-state notes, actions, evidence, and status. Ten sections are mapped to the ten numbered workstreams in the supplied brief; the exact adviser comment sheet was not available.\n- `FORECASTING_VERIFICATION_REPORT.docx` — reproduced revenue dataset summary, model results, prediction/error tables, fold method, legacy one-row explanation, configuration, and limitations.\n- `SYSTEM_TESTING_REPORT.docx` — current local test commands/results, limited live read-only observations, and the preserved 78-case distinction.\n- `ADVISER_COMPLIANCE_MATRIX.docx` — quick status table with source caveat.\n- `ETHICS_CHRONOLOGY.docx` — actual documentation status, unverified dates, proposed wording, and questions for the university ethics office.\n- `STAKEHOLDER_ACKNOWLEDGMENT.docx` — blank editable review/signature form; no approval is asserted.\n- `FORECASTING_EVIDENCE_PACKAGE.zip` — sanitized monthly aggregates, forecasting code, requirements, audit JSON, predictions, and reproduction instructions. It excludes the transaction workbook because it contains client and reference details.\n- `SYSTEM_TESTING_EVIDENCE.zip` — actual local logs/tests, prior historical retest note, and genuine screenshots.\n- `SCREENSHOTS/` — genuine dashboard/API captures dated 2026-12-01; browser chrome was cropped only.\n- `evidence/actual-test-execution-2026-12-01.log` — actual local checks; `evidence/revenue-forecast-audit-2026-12-01.json` — workbook reproduction output.\n\n## Main verified findings\n\nThe cleaned workbook has 222 included transactions, 19 observed months from 2024-02 to 2026-08, and reconciles to PHP 12,425,321.50. Missing periods were not filled with zeros. The workbook SHA-256 is `b6999879c2afac6e43d19ed68e2cf59baaba2ff22269c12df34a59161745876d`. The 3-month fixed-origin holdout has one fold: Naive has the lowest MAE and MAPE, and Random Forest has the lowest RMSE. XGBoost's May–July expanding one-step MAPE is 32.85% (3 observations); its seven-observation one-step MAPE is 694.84%. No universal XGBoost superiority is supported.\n\nLocal tests on 2026-12-01: 21 frontend unit tests, 25 Python tests, 14 PHP order-status assertions, PHP lint for three files, TypeScript, Vite build, and workbook reproduction passed. The Vite build reports an existing >500 kB chunk-size advisory.\n\nThe original functional test result remains 78 total, 73 passed, 2 failed, 3 blocked. Do not revise it to 78 passed: the available retest record does not verify the affected manual cases; blocked case IDs are missing.\n\n## Remaining limitations / your actions\n\n1. Compare the ten workstream guide entries with Ma'am Divine's original verbatim comment sheet; provide that sheet if exact quote-by-quote mapping is required.\n2. Insert the approved passages yourself, then refresh the Table of Contents, List of Tables/Figures, appendix references, and page numbers.\n3. Ask the university ethics office for the applicable review/permission determination and document dates from genuine records. Do not state ethics approval without documentary proof.\n4. Obtain original functional case ledger to identify the three blocked IDs and run manual authenticated retests for JAC-TC07.2 and JAC-TC12.2. Preserve original 78-case counts.\n5. Get stakeholder review for FR-01/06/07/09 before adding scope.\n6. For production integration verification, use an approved test/staging account and safe test data. A fresh production import/run was not initiated. The local shell earlier could not resolve Render DNS; the browser later reached health and dashboard. Cold start is plausible but does not conclusively explain the original fetch failure. PHP server logs and a captured preflight/network trace are still needed for a definitive incident diagnosis.\n7. Review whether the cropped screenshots may be shared outside the project; they show company-level operational figures.\n\n## Manuscript sections to update\n\n- Chapter 2 — Research Design / Forecasting Methodology: features, gap handling, folds, XGBoost configuration, parameter-tuning limitation, Linear Regression limitations, and ethics paragraph only after ethics-office guidance.\n- Chapter 3 — Forecasting Evaluation, Discussion, Findings: separate one-step and fixed-origin comparison tables; qualify small test samples; separate future projections.\n- Chapter 3 — Functional Testing, Requirement Traceability, Findings: retain the 73/2/3 historical result; remove unsupported 78-passed retest statements; detail FR-01, FR-06, FR-07, FR-09 partial verification.\n- Chapter 4 — Conclusions/Recommendations: avoid generalized XGBoost superiority; recommend data-coverage improvements, requirement completion, stakeholder validation, and real retesting.\n- Abstract: update results only after author/adviser approval.\n- Front matter: refresh TOC, lists of tables/figures, appendix references, and page numbers after editing.\n'''
(OUT/'README.md').write_text(readme,encoding='utf-8')
print('Generated reports and evidence bundles:', *(p.name for p in OUT.iterdir() if p.is_file()), sep='\n- ')
