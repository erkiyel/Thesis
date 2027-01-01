import { useEffect, useMemo, useState, type ChangeEvent } from 'react';
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AlertTriangle, Archive, ArrowDown, BrainCircuit, DollarSign, FileSpreadsheet, Info, Percent, RefreshCw, Trash2, TrendingDown, TrendingUp, type LucideIcon } from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import { DatabaseLoading } from '@/components/database-loading';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Tooltip as InfoTooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { apiRequest, formatDate } from '@/lib/api';
import { normalizeRevenueRun, parseRevenueImportsResponse, parseRevenueRunsResponse, type HistoricalImport, type ImportReviewStatus, type RevenueMetrics, type RevenueRun } from '@/lib/revenue-forecast-data';

type Metrics = RevenueMetrics;
type RevenuePreview = { valid: boolean; importId: string | null; duplicateUpload?: boolean; rawRowCount: number; validRows: number; reviewRows?: number; invalidRows: number; duplicateRows: number; errors: Array<{ row: number; messages: string[] }>; errorsTruncated?: boolean; columns?: Record<string, string>; historicalStartDate?: string; historicalEndDate?: string; observedMonths: number; missingMonths: string[]; reconciliationErrors?: Array<{ month: string; transactionRevenue: number | null; monthlySheetRevenue: number | null; transactionRecordCount: number | null; monthlySheetRecordCount: number | null }>; monthlyRevenue?: Array<{ month: string; revenue: number | null; records: number | null; coverage: string; notes: string }>; unresolvedReviewRows?: Array<{ sourceRow: number; transactionDate: string | null; clientName: string | null; productDescription: string | null; customerType: string | null; siNumber: string | null; qualityNotes: string | null }>; preview: Array<{ date?: string; transactionDate?: string | null; salesAmount: number; invoiceReference?: string | null; siNumber?: string | null; customer?: string | null; clientName?: string | null; productDescription: string | null; sourceRow: number }> };
type ChartPoint = { period: string; actualRevenue: number | null; forecastRevenue: number | null; validationForecastRevenue: number | null };
type HistoricalForecastRow = { period: string; actualRevenue: number; predictedRevenue: number; absoluteError: number; absolutePercentageError: number | null; originPeriod?: string; horizon?: number };

function parseRevenuePreviewResponse(value: unknown): RevenuePreview {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw new Error('Forecast preview API returned an invalid response object.');
  const response = value as Record<string, unknown>;
  if (typeof response.valid !== 'boolean' || (response.importId !== null && response.importId !== undefined && typeof response.importId !== 'string')) {
    throw new Error('Forecast preview API returned an invalid response: import validity or ID is missing.');
  }
  for (const field of ['rawRowCount', 'validRows', 'invalidRows', 'duplicateRows', 'observedMonths']) {
    if (typeof response[field] !== 'number' || !Number.isFinite(response[field])) throw new Error(`Forecast preview API returned an invalid response: "${field}" must be a number.`);
  }
  const arrayFields = ['errors', 'missingMonths', 'preview', 'reconciliationErrors', 'monthlyRevenue', 'unresolvedReviewRows'] as const;
  for (const field of arrayFields) {
    const fieldValue = response[field];
    if (fieldValue !== undefined && fieldValue !== null && !Array.isArray(fieldValue)) throw new Error(`Forecast preview API returned an invalid response: "${field}" must be an array.`);
  }
  const arrays = Object.fromEntries(arrayFields.map((field) => [field, response[field] ?? []]));
  return { ...response, ...arrays, importId: response.importId ?? null } as RevenuePreview;
}

const money = (value: number | null | undefined) => value == null ? '—' : new Intl.NumberFormat('en-PH', { style: 'currency', currency: 'PHP', maximumFractionDigits: 2 }).format(value);
const metricHelp = {
  MAE: {
    label: 'Average monthly miss',
    acronym: 'MAE',
    fullName: 'Mean Absolute Error',
    icon: DollarSign as LucideIcon,
    help: 'The average peso difference between the forecast and actual monthly sales. Lower is better.',
    summary: 'How far the forecast is usually from actual monthly sales.',
  },
  MAPE: {
    label: 'Typical percentage miss',
    acronym: 'MAPE',
    fullName: 'Mean Absolute Percentage Error',
    icon: Percent as LucideIcon,
    help: 'The average percentage difference between the forecast and actual sales. Zero-sales months are excluded because a percentage cannot be calculated for them. Lower is better.',
    summary: 'The typical percentage difference from actual sales.',
  },
  RMSE: {
    label: 'Large-miss score',
    acronym: 'RMSE',
    fullName: 'Root Mean Squared Error',
    icon: AlertTriangle as LucideIcon,
    help: 'A score that gives extra weight to unusually large forecast misses. Lower is better; a high value signals a few difficult months.',
    summary: 'Whether a few months had unusually large forecast misses.',
  },
} as const;
const TEMPORAL_EVALUATION_VERSION = 'revenue_xgboost_temporal_eval_v4';

function evaluationLabel(run: RevenueRun) {
  if (run.evaluationMethod === 'chronological_walk_forward' && run.forecastVersion !== TEMPORAL_EVALUATION_VERSION) {
    return 'legacy fixed-origin recursive evaluation';
  }
  return run.evaluationMethod.replaceAll('_', ' ');
}

function xgboostExplanation(run: RevenueRun) {
  const xgboost = run.modelComparisons.find((item) => item.modelType === 'xgboost');
  if (!xgboost || xgboost.metrics.testObservations === 0) {
    return 'XGBoost is the primary model because it can learn nonlinear relationships between calendar timing, seasonality, and recent revenue lags while remaining regularized and deterministic for this small tabular dataset. This run has no held-out test months, so the displayed metrics cannot establish that it is more accurate yet.';
  }
  const metricNames = { mae: 'average monthly miss (MAE)', mape: 'typical percentage miss (MAPE)', rmse: 'large-miss score (RMSE)' } as const;
  const wins = (Object.keys(metricNames) as Array<keyof typeof metricNames>).filter((metric) => {
    const values = run.modelComparisons
      .map((item) => item.metrics[metric])
      .filter((value): value is number => typeof value === 'number' && Number.isFinite(value));
    return typeof xgboost.metrics[metric] === 'number' && values.length > 0 && xgboost.metrics[metric] === Math.min(...values);
  });
  const winText = wins.length ? `It has the lowest ${wins.map((metric) => metricNames[metric]).join(', ')} in this validation window.` : 'Another method is lower on at least one reported metric in this validation window, so the comparison is shown transparently rather than treated as proof of universal superiority.';
  return `XGBoost is the primary model because it can learn nonlinear relationships between calendar timing, seasonality, and recent revenue lags, with regularization that helps control overfitting on a small sales history. ${winText} Lower average monthly miss, typical percentage miss, and large-miss score indicate smaller validation errors; these scores describe this run only and should be rechecked as more sales are added.`;
}

function MetricCard({ name, value }: { name: keyof typeof metricHelp; value: number | null | undefined }) {
  const metric = metricHelp[name];
  const Icon = metric.icon;
  const displayValue = name === 'MAPE' ? value == null ? '—' : `${value.toFixed(2)}%` : money(value);
  return <div className="rounded-xl border border-border bg-background p-4"><div className="flex items-start gap-3"><span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-secondary text-primary"><Icon size={17} aria-hidden="true" /></span><div className="min-w-0 flex-1"><p className="font-semibold">{metric.label}</p><p className="mt-0.5 text-[11px] text-muted-foreground">{metric.acronym} · {metric.fullName}</p></div><InfoTooltip><TooltipTrigger asChild><button type="button" aria-label={`Explain ${metric.label}`} className="inline-flex size-6 shrink-0 items-center justify-center rounded-full hover:bg-secondary"><Info size={13} /></button></TooltipTrigger><TooltipContent className="max-w-72">{metric.help}</TooltipContent></InfoTooltip></div><p className="mt-4 font-serif text-2xl font-extrabold">{displayValue}</p><p className="mt-1 text-xs leading-5 text-muted-foreground">{metric.summary}</p><p className="mt-3 flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-emerald-700"><ArrowDown size={13} aria-hidden="true" /> Lower is better</p></div>;
}

function ForecastReadingGuide() {
  return <div className="mt-4 rounded-xl border border-border bg-secondary/30 p-3"><div className="flex items-start gap-3"><span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-background text-primary"><TrendingDown size={16} aria-hidden="true" /></span><div><h4 className="text-sm font-semibold">How to read forecast quality</h4><p className="mt-1 text-xs leading-5 text-muted-foreground">Lower scores mean the past forecasts were closer to actual sales. Hover over a metric for its meaning; the comparison table below shows the month-by-month result.</p></div></div></div>;
}

function HistoricalForecastComparison({ rows }: { rows: HistoricalForecastRow[] }) {
  const displayedRows = rows.slice(-6);
  return <div className="mt-5 overflow-x-auto rounded-xl border border-border"><div className="border-b border-border px-4 py-3"><h4 className="font-semibold">Previous sales vs previous forecast</h4><p className="mt-1 text-xs leading-5 text-muted-foreground">These are back-tested monthly predictions. Each forecast was made using information available before that month. 100% means an exact match; lower percentages mean a larger difference.</p></div><table className="w-full min-w-[720px] text-left text-sm"><thead><tr className="border-b border-border font-mono text-[10px] uppercase text-muted-foreground"><th className="p-3">Month</th><th className="p-3">Actual sales (PHP)</th><th className="p-3">Previous forecast (PHP)</th><th className="p-3">Difference (PHP)</th><th className="p-3">Forecast closeness (%)</th></tr></thead><tbody>{displayedRows.map((row, index) => { const closeness = forecastCloseness(row.actualRevenue, row.predictedRevenue, row.absolutePercentageError); return <tr key={`${row.period}-${row.horizon ?? 1}-${index}`} className="border-b border-border/60"><td className="p-3 font-semibold">{row.period}</td><td className="p-3">{money(row.actualRevenue)}</td><td className="p-3">{money(row.predictedRevenue)}</td><td className="p-3">{money(row.absoluteError)}</td><td className="p-3 font-semibold">{closeness == null ? 'Unavailable' : `${closeness.toFixed(1)}%`}</td></tr>; })}</tbody></table><p className="px-4 py-3 text-xs text-muted-foreground">Showing the latest {displayedRows.length} of {rows.length} tested months. Open technical evaluation details below for the full history.</p></div>;
}

function mergeChart(run: RevenueRun | null): ChartPoint[] {
  if (!run) return [];
  const points = new Map<string, ChartPoint>();
  for (const item of run.actualMonthlyRevenue ?? []) points.set(item.period, { period: item.period, actualRevenue: item.actualRevenue, forecastRevenue: null, validationForecastRevenue: null });
  for (const period of run.missingMonths ?? []) {
    if (!points.has(period)) points.set(period, { period, actualRevenue: null, forecastRevenue: null, validationForecastRevenue: null });
  }
  const historicalEvaluation = run.oneStepEvaluation?.models.find((item) => item.modelType === 'xgboost')
    ?? run.modelComparisons.find((item) => item.modelType === 'xgboost');
  for (const item of historicalEvaluation?.evaluationPredictions ?? []) {
    const point = points.get(item.period) ?? { period: item.period, actualRevenue: item.actualRevenue, forecastRevenue: null, validationForecastRevenue: null };
    point.validationForecastRevenue = item.predictedRevenue;
    points.set(item.period, point);
  }
  for (const item of run.forecastMonthlyRevenue ?? []) {
    const point = points.get(item.period) ?? { period: item.period, actualRevenue: null, forecastRevenue: null, validationForecastRevenue: null };
    point.forecastRevenue = item.forecastRevenue;
    points.set(item.period, point);
  }
  return [...points.values()].sort((a, b) => a.period.localeCompare(b.period));
}

function forecastCloseness(actual: number, predicted: number, absolutePercentageError: number | null) {
  if (actual === 0 || !Number.isFinite(actual) || !Number.isFinite(predicted) || absolutePercentageError == null) return null;
  return Math.max(0, 100 - absolutePercentageError);
}

export default function RevenueForecastDashboard({ role = 'admin' }: { role?: 'admin' | 'manager' }) {
  const [runs, setRuns] = useState<RevenueRun[]>([]);
  const [imports, setImports] = useState<HistoricalImport[]>([]);
  const [reviewAvailable, setReviewAvailable] = useState<boolean | null>(null);
  const [selectedSource, setSelectedSource] = useState<string | null>(null);
  const [workbookOnly, setWorkbookOnly] = useState(false);
  const [selectedRunId, setSelectedRunId] = useState('');
  const [reviewing, setReviewing] = useState(false);
  const [horizon, setHorizon] = useState(1);
  const [preview, setPreview] = useState<RevenuePreview | null>(null);
  const [loading, setLoading] = useState(true);
  const [previewing, setPreviewing] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const [forecastError, setForecastError] = useState('');
  const [importError, setImportError] = useState('');
  const [deletingImportId, setDeletingImportId] = useState('');
  const [retentionRunning, setRetentionRunning] = useState(false);
  const [retentionStatus, setRetentionStatus] = useState('');
  const canUseWorkbooks = reviewAvailable === true && !importError;
  const requestedSource = selectedSource ?? (reviewAvailable === false ? 'system' : 'all');
  const source = requestedSource === 'system' || (canUseWorkbooks
    && (requestedSource === 'all' || imports.some((item) => item.id === requestedSource && item.reviewStatus === 'approved')))
    ? requestedSource
    : '';
  const individualWorkbook = Boolean(source && source !== 'all' && source !== 'system');

  const revenueRuns = useMemo(() => runs.filter((run) => run.predictionTarget === 'monthly_sales_revenue_php'), [runs]);
  const selectedRun = revenueRuns.find((run) => run.id === selectedRunId) ?? revenueRuns[0] ?? null;
  const chartData = useMemo(() => mergeChart(selectedRun), [selectedRun]);
  const xgboostEvaluation = selectedRun?.oneStepEvaluation?.models.find((comparison) => comparison.modelType === 'xgboost');
  const fixedOriginXgboostEvaluation = selectedRun?.modelComparisons?.find((comparison) => comparison.modelType === 'xgboost');
  const historicalEvaluation = xgboostEvaluation ?? fixedOriginXgboostEvaluation;

  async function refresh() {
    setLoading(true);
    setError('');
    await Promise.all([refreshRuns(), refreshImportsOnly()]);
  }

  async function refreshRuns() {
    try {
      const availableRuns = parseRevenueRunsResponse(await apiRequest<unknown>('/admin/forecasts', { cache: 'no-store' }));
      setRuns(availableRuns);
      setSelectedRunId((current) => availableRuns.some((run) => run.id === current) ? current : availableRuns.find((run) => run.predictionTarget === 'monthly_sales_revenue_php')?.id ?? '');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to load revenue forecast data.');
    } finally { setLoading(false); }
  }

  useEffect(() => { void refresh(); }, []);

  async function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const next = event.currentTarget.files?.[0] ?? null;
    event.currentTarget.value = '';
    setPreview(null); setError('');
    if (!next) return;
    if (!next.name.toLowerCase().endsWith('.xlsx') || next.size < 1 || next.size > 10 * 1024 * 1024) {
      setError('Choose a non-empty .xlsx workbook up to 10 MB.'); return;
    }
    const body = new FormData(); body.append('file', next);
    setPreviewing(true);
    try {
      const result = parseRevenuePreviewResponse(await apiRequest<unknown>('/admin/forecasts/preview', { method: 'POST', body }));
      setPreview(result);
      if (result.importId && result.valid) {
        setSelectedSource(result.importId);
        await refreshImportsOnly();
      } else if (!result.valid) setError('Correct the invalid records before forecasting. No import was saved.');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to validate the workbook.');
    } finally { setPreviewing(false); }
  }

  async function runForecast() {
    if (!source) return;
    setRunning(true); setError('');
    setForecastError('');
    try {
      const forecastSource = individualWorkbook && workbookOnly ? `workbook:${source}` : source;
      const response = await apiRequest<unknown>('/admin/forecasts/run', { method: 'POST', body: JSON.stringify({ horizon, source: forecastSource }) });
      const result = normalizeRevenueRun(response, 0);
      if (result.predictionTarget !== 'monthly_sales_revenue_php') throw new Error('Forecast run API returned a record for an unexpected prediction target.');
      setRuns((current) => [result, ...current.filter((run) => run.id !== result.id)]);
      setSelectedRunId(result.id);
      await refreshImportsOnly();
    } catch (cause) {
      setForecastError(cause instanceof TypeError
        ? 'The browser did not receive a response from the forecast server. Refresh Saved runs before retrying in case the forecast was saved.'
        : cause instanceof Error ? cause.message : 'Unable to generate the revenue forecast.');
    } finally { setRunning(false); }
  }

  async function reviewImport(id: string, reviewStatus: ImportReviewStatus) {
    setReviewing(true); setError('');
    try {
      await apiRequest<unknown>(`/admin/forecasts/imports/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify({ reviewStatus }) });
      if (reviewStatus === 'approved') setSelectedSource(id);
      await refreshImportsOnly();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to update import status.');
    } finally { setReviewing(false); }
  }

  async function deleteImport(item: HistoricalImport) {
    const confirmed = window.confirm(
      `Delete "${item.fileName}"? This permanently removes the Excel sales report from the available forecast sources. The existing saved history is retained, and the system will immediately try to create a new forecast from the remaining approved reports and paid system sales.`,
    );
    if (!confirmed) return;
    setDeletingImportId(item.id); setError(''); setForecastError(''); setRetentionStatus('');
    try {
      const response = await apiRequest<{ message?: string; reforecast?: unknown; reforecastError?: string | null }>(
        `/admin/forecasts/imports/${encodeURIComponent(item.id)}`,
        { method: 'DELETE', body: JSON.stringify({ horizon }) },
      );
      setPreview(null);
      if (selectedSource === item.id) { setSelectedSource('all'); setWorkbookOnly(false); }
      if (response.reforecast) {
        const result = normalizeRevenueRun(response.reforecast, 0);
        setRuns((current) => [result, ...current.filter((run) => run.id !== result.id)]);
        setSelectedRunId(result.id);
      } else {
        await refreshRuns();
      }
      await refreshImportsOnly();
      setRetentionStatus(response.message ?? `${item.fileName} was deleted.`);
      if (response.reforecastError) setForecastError(`Report deleted, but reforecasting failed: ${response.reforecastError}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to delete the Excel sales report.');
    } finally { setDeletingImportId(''); }
  }

  async function applyRetention() {
    const confirmed = window.confirm(
      'Apply the sales retention policy? Complete reports older than 5 years will be archived and reports older than 15 years will be permanently deleted. Archived or deleted reports will be removed from future forecasts.',
    );
    if (!confirmed) return;
    setRetentionRunning(true); setError(''); setForecastError(''); setRetentionStatus('');
    try {
      const response = await apiRequest<{ archivedCount: number; deletedCount: number; purgedArchiveCount: number; reforecast?: unknown; reforecastError?: string | null }>(
        '/admin/forecasts/retention',
        { method: 'POST', body: JSON.stringify({ horizon }) },
      );
      if (response.reforecast) {
        const result = normalizeRevenueRun(response.reforecast, 0);
        setRuns((current) => [result, ...current.filter((run) => run.id !== result.id)]);
        setSelectedRunId(result.id);
      } else {
        await refreshRuns();
      }
      await refreshImportsOnly();
      setRetentionStatus(`Retention applied: ${response.archivedCount} report(s) archived, ${response.deletedCount} report(s) deleted, and ${response.purgedArchiveCount} archived record(s) purged.`);
      if (response.reforecastError) setForecastError(`Retention completed, but reforecasting failed: ${response.reforecastError}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to apply the sales retention policy.');
    } finally { setRetentionRunning(false); }
  }

  async function refreshImportsOnly() {
    try {
      const response = await apiRequest<{ reviewAvailable?: boolean }>('/admin/forecasts/imports', { cache: 'no-store' });
      setImports(parseRevenueImportsResponse(response));
      setReviewAvailable(response.reviewAvailable !== false);
      setImportError('');
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Unable to refresh historical imports.';
      setImportError(message.includes('column forecast_imports.review_status does not exist')
        ? 'Historical import review is unavailable until the forecast import review migration is applied.'
        : message);
    }
  }

  return <AppShell role={role} title={role === 'admin' ? 'Admin home' : 'Manager home'} eyebrow="Operations workspace">
    <div className="page-enter space-y-6">
      <header><p className="font-mono text-[10px] uppercase tracking-[0.18em] text-primary">Revenue forecasting</p><h2 className="mt-3 font-serif text-4xl font-extrabold tracking-[-0.045em]">Monthly sales revenue</h2><p className="mt-3 max-w-3xl text-sm leading-6 text-muted-foreground">XGBoost forecasts recorded revenue in Philippine pesos. This estimates company-wide revenue; it is not a medicine-demand or restocking forecast.</p></header>
      {error && <div role="alert" className="rounded-lg border border-destructive/25 bg-destructive/5 px-4 py-3 text-sm text-destructive">{error}</div>}

      <section className="rounded-2xl border border-border bg-card p-6 sm:p-8">
        <div className="flex items-start gap-4"><span className="flex size-10 items-center justify-center rounded-xl bg-secondary text-primary"><FileSpreadsheet size={18} /></span><div><h3 className="font-serif text-2xl font-extrabold">Historical revenue import</h3><p className="mt-2 text-sm text-muted-foreground">Use Payment Date and Sales Amount (PHP) for new reports. For historical reports, Date must represent the recorded revenue date. If the workbook has a Monthly Revenue sheet, its totals must match the dates used for revenue.</p></div></div>
        {importError && <p role="alert" className="mt-4 text-sm text-destructive">{importError}</p>}
        {reviewAvailable === false && <p role="status" className="mt-4 text-sm text-muted-foreground">Saved workbooks are listed below. Workbook review and forecasting from workbooks require the database migration.</p>}
        <label className="mt-5 grid w-fit gap-2 text-xs font-semibold text-muted-foreground">
          Historical source
          <select className="h-10 min-w-64 rounded-md border border-input bg-background px-3 text-sm" value={source} disabled={running || reviewing} onChange={(event) => { setSelectedSource(event.target.value); setWorkbookOnly(false); setPreview(null); setError(''); }}>
            <option value="" disabled>{reviewAvailable === null && !importError ? 'Loading workbook options…' : 'Choose a forecast source'}</option>
            <option value="all" disabled={!canUseWorkbooks}>All approved workbooks + system sales</option>
            <option value="system">Paid system sales only</option>
            {imports.map((item) => <option key={item.id} value={item.id} disabled={!canUseWorkbooks || item.reviewStatus !== 'approved'}>
              {item.fileName} · {item.validRows.toLocaleString()} included rows
              {reviewAvailable === false ? ' · Review unavailable' : item.reviewStatus === 'pending' ? ' · Pending review' : item.reviewStatus === 'test_only' ? ' · Test only' : ''}
            </option>)}
          </select>
        </label>
        {individualWorkbook && <div className="mt-3 space-y-1">
          <label className="flex w-fit items-center gap-2 text-sm">
            <input type="checkbox" checked={workbookOnly} disabled={running || reviewing} onChange={(event) => setWorkbookOnly(event.target.checked)} />
            Use this workbook only
          </label>
          {workbookOnly && <p className="text-sm text-muted-foreground">The historical projection starts after the last revenue month in this workbook.</p>}
        </div>}
        {source === 'all' && !imports.some((item) => item.reviewStatus === 'approved') && <p className="mt-2 text-sm text-muted-foreground">No workbooks are approved. This source currently includes paid system sales only.</p>}
        {canUseWorkbooks && imports.some((item) => item.reviewStatus === 'pending') && <p className="mt-2 text-sm text-muted-foreground">To select a pending workbook, set its review status below to Approved for forecasting.</p>}
        <div className="mt-5 flex flex-wrap items-end gap-4"><label className="grid gap-2 text-xs font-semibold text-muted-foreground">Revenue workbook (.xlsx)<Input type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={(event) => void chooseFile(event)} /></label>{previewing && <span role="status" className="text-sm text-muted-foreground">Validating source rows…</span>}{preview?.valid && <span role="status" className="text-sm text-emerald-700">{preview.validRows.toLocaleString()} included rows{preview.duplicateUpload ? ' · this workbook was already imported' : ' · saved as source import'}</span>}</div>
        <p className="mt-4 text-sm text-muted-foreground">Forecasts use approved imports and paid system sales. Every new run re-reads the current paid orders, so completed payments accumulate into the next run; saved runs remain historical snapshots. System sales count in the payment month at every delivery status. Approve verified real sales after checking overlap. For sales represented by a system order, include its System Order ID. Use invoice line IDs when one invoice has repeated product lines.</p>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-muted-foreground">Reports older than 5 years can be archived for audit. Reports older than 15 years are permanently removed.</p>
          <Button type="button" variant="outline" size="sm" disabled={retentionRunning || reviewing || running || previewing} onClick={() => void applyRetention()}><Archive size={14} /> {retentionRunning ? 'Applying retention…' : 'Apply retention policy'}</Button>
        </div>
        {retentionStatus && <p role="status" className="mt-3 text-sm text-emerald-700">{retentionStatus}</p>}
        {imports.length > 0 && <ul className="mt-3 space-y-2">{imports.map((item) => <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-border py-2 text-sm">
          <span>{item.fileName} · {item.validRows.toLocaleString()} included rows · {formatDate(item.createdAt)}</span>
          <div className="flex flex-wrap items-center gap-2">
            {reviewAvailable && <select aria-label={`Review status for ${item.fileName}`} className="h-9 rounded-md border border-input bg-background px-2" value={item.reviewStatus} disabled={reviewing || running || previewing || Boolean(deletingImportId) || retentionRunning} onChange={(event) => void reviewImport(item.id, event.target.value as ImportReviewStatus)}>
              <option value="pending">Pending review</option>
              <option value="approved">Approved for forecasting</option>
              <option value="test_only">Test only</option>
            </select>}
            <Button type="button" variant="destructive" size="sm" aria-label={`Delete ${item.fileName}`} disabled={reviewing || running || previewing || retentionRunning || Boolean(deletingImportId)} onClick={() => void deleteImport(item)}><Trash2 size={14} /> {deletingImportId === item.id ? 'Deleting…' : 'Delete'}</Button>
          </div>
        </li>)}</ul>}
        {preview && <div className="mt-5 space-y-4 rounded-xl border border-border p-4"><div className="flex flex-wrap gap-2 text-xs"><span className="rounded-md bg-secondary px-3 py-2">Clean sales rows: {preview.rawRowCount}</span><span className="rounded-md bg-emerald-600/10 px-3 py-2 text-emerald-800">Included: {preview.validRows}</span><span className="rounded-md bg-orange-500/10 px-3 py-2 text-orange-800">Duplicate rows excluded: {preview.duplicateRows}</span><span className="rounded-md bg-orange-500/10 px-3 py-2 text-orange-800">Needs review: {preview.reviewRows ?? 0}</span><span className="rounded-md bg-secondary px-3 py-2">Observed revenue months: {preview.observedMonths}</span></div><p className="text-xs text-muted-foreground">Monthly Revenue totals reconcile against Included transactions. Missing months remain unknown and are never filled with zero. {preview.historicalStartDate} to {preview.historicalEndDate}</p>{preview.missingMonths.length > 0 && <p className="text-xs text-orange-800">Reporting gaps: {preview.missingMonths.join(', ')}</p>}{preview.reconciliationErrors?.length ? <ul className="space-y-1 text-xs text-destructive">{preview.reconciliationErrors.map((row) => <li key={row.month}>{row.month}: transaction total {money(row.transactionRevenue)} / {row.transactionRecordCount ?? 0} rows; monthly sheet {money(row.monthlySheetRevenue)} / {row.monthlySheetRecordCount ?? 0} rows.</li>)}</ul> : <p className="text-xs text-emerald-700">Transaction amounts and record counts match the Monthly Revenue sheet.</p>}{preview.errors.length > 0 && <ul className="space-y-1 text-xs text-destructive">{preview.errors.slice(0, 10).map((row) => <li key={row.row}>Row {row.row}: {row.messages.join(' ')}</li>)}</ul>}{preview.unresolvedReviewRows?.length ? <div className="rounded-lg bg-orange-500/5 p-3 text-xs"><p className="font-semibold text-orange-900">Excluded review rows</p>{preview.unresolvedReviewRows.map((row) => <p key={row.sourceRow} className="mt-1 text-orange-900">Row {row.sourceRow}: {row.clientName ?? 'Client not recorded'} · {row.productDescription ?? 'Product not recorded'} · {row.qualityNotes ?? 'Needs review'}</p>)}</div> : null}{preview.monthlyRevenue?.length ? <div className="max-h-52 overflow-auto rounded-lg border border-border"><table className="w-full min-w-[450px] text-left text-xs"><thead className="sticky top-0 bg-background"><tr className="border-b border-border"><th className="p-2">Month</th><th className="p-2">Included sales</th><th className="p-2">Transactions</th><th className="p-2">Coverage</th></tr></thead><tbody>{preview.monthlyRevenue.map((row) => <tr key={row.month} className="border-b border-border/50"><td className="p-2">{row.month}</td><td className="p-2">{money(row.revenue)}</td><td className="p-2">{row.records ?? '—'}</td><td className="p-2">{row.coverage}</td></tr>)}</tbody></table></div> : <div className="overflow-x-auto"><table className="w-full min-w-[650px] text-left text-xs"><thead><tr className="border-b border-border"><th className="p-2">Date</th><th className="p-2">Customer / Institution</th><th className="p-2">Invoice</th><th className="p-2">Product description</th><th className="p-2">Sales amount</th></tr></thead><tbody>{preview.preview.slice(0, 8).map((row, index) => <tr key={`${row.sourceRow}-${index}`} className="border-b border-border/50"><td className="p-2">{row.date ?? row.transactionDate ?? '—'}</td><td className="p-2">{row.customer ?? row.clientName ?? '—'}</td><td className="p-2">{row.invoiceReference ?? row.siNumber ?? '—'}</td><td className="p-2">{row.productDescription ?? '—'}</td><td className="p-2">{money(row.salesAmount)}</td></tr>)}</tbody></table></div>}</div>}
      </section>

      <section className="rounded-2xl border border-border bg-card p-6 sm:p-8">
        <div className="flex flex-wrap items-end justify-between gap-4"><div className="flex items-start gap-4"><span className="flex size-10 items-center justify-center rounded-xl bg-secondary text-primary"><BrainCircuit size={18} /></span><div><p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">XGBoost Regressor</p><h3 className="mt-2 font-serif text-2xl font-extrabold">Generate a revenue forecast</h3></div></div><div className="flex items-end gap-3"><label className="grid gap-1 text-xs font-medium">Horizon<select value={horizon} onChange={(event) => setHorizon(Number(event.target.value))} className="h-10 rounded-md border border-input bg-background px-3 text-sm">{[1, 3, 6, 12].map((months) => <option key={months} value={months}>{months} months</option>)}</select></label><Button type="button" disabled={!source || running || previewing || reviewing} onClick={() => void runForecast()}>{running ? 'Evaluating…' : 'Run forecast'} <TrendingUp size={16} /></Button></div></div>
         <p className="mt-3 text-xs text-muted-foreground">Requires at least 3 observed monthly revenue totals to create a forecast. Consecutive months are preferred; if calendar gaps remain but at least 3 observed months exist, a sparse-history forecast can still be created with a clear data-limitation warning. Missing months are never treated as zero. Walk-forward comparisons use only valid chronological test folds, so metrics can be unavailable when history is short or sparse.</p>
        {forecastError && <p role="alert" className="mt-3 rounded-lg border border-destructive/25 bg-destructive/5 px-4 py-3 text-sm text-destructive">Forecast generation failed. {forecastError}</p>}
        {(running || previewing) && <p role="status" aria-live="polite" className="mt-3 text-sm text-muted-foreground">{running ? 'Running chronological evaluation and saving the forecast…' : 'Validating the revenue workbook…'}</p>}
      </section>

      {selectedRun ? <>
        <details className="rounded-2xl border border-border bg-card p-6 sm:p-8"><summary className="cursor-pointer list-none font-serif text-2xl font-extrabold marker:hidden">How was this forecast evaluated?</summary><div className="mt-3 border-t border-border pt-4"><p className="text-sm leading-6 text-muted-foreground">{xgboostExplanation(selectedRun)}</p><p className="mt-2 text-xs text-muted-foreground">The quality cards use business-friendly names: average monthly miss (MAE), typical percentage miss (MAPE), and large-miss score (RMSE). Lower values are better for all three.</p></div></details>
        <section className="rounded-2xl border border-border bg-card p-6 sm:p-8">
          {selectedRun.sourceAudit?.workbookOnly && <p className="mb-4 text-sm text-muted-foreground">Historical forecast using one approved workbook.</p>}
          {forecastError && <p className="mb-4 text-sm text-muted-foreground">Showing a saved forecast. Refresh Saved runs to check whether the latest request completed.</p>}
          <div className="flex flex-wrap items-start justify-between gap-4"><div><p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">Selected run</p><h3 className="mt-2 font-serif text-2xl font-extrabold">Forecast summary</h3><p className="mt-1 text-sm text-muted-foreground">{selectedRun.historicalStartDate ?? '—'} through {selectedRun.historicalEndDate ?? '—'} · {selectedRun.forecastHorizon}-month horizon · {evaluationLabel(selectedRun)}</p></div><span className="rounded-full bg-secondary px-3 py-1 text-xs font-semibold">{selectedRun.modelLabel}</span></div>
           <div className="mt-5 grid gap-3 sm:grid-cols-3"><MetricCard name="MAE" value={selectedRun.metrics.mae} /><MetricCard name="MAPE" value={selectedRun.metrics.mape} /><MetricCard name="RMSE" value={selectedRun.metrics.rmse} /></div><ForecastReadingGuide />
           {historicalEvaluation?.evaluationPredictions?.length ? <HistoricalForecastComparison rows={historicalEvaluation.evaluationPredictions} /> : <p className="mt-5 rounded-lg bg-secondary/40 px-4 py-3 text-sm text-muted-foreground">A previous-sales comparison will appear after this run has enough historical test months.</p>}
          {selectedRun.forecastMonthlyRevenue.length > 0 && <div className="mt-5 overflow-x-auto rounded-xl border border-border"><div className="border-b border-border px-4 py-3"><h4 className="font-semibold">Projected monthly revenue</h4><p className="mt-1 text-xs text-muted-foreground">Future XGBoost values are shown even when historical validation metrics are unavailable.</p></div><table className="w-full min-w-[360px] text-left text-sm"><thead><tr className="border-b border-border font-mono text-[10px] uppercase text-muted-foreground"><th className="p-3">Forecast month</th><th className="p-3">Projected revenue (PHP)</th></tr></thead><tbody>{selectedRun.forecastMonthlyRevenue.map((row) => <tr key={row.period} className="border-b border-border/60"><td className="p-3">{row.period}</td><td className="p-3 font-semibold">{money(row.forecastRevenue)}</td></tr>)}</tbody></table></div>}
           {selectedRun.horizonComparisons && selectedRun.horizonComparisons.length > 0 && <div className="mt-5 overflow-x-auto rounded-xl border border-border"><div className="border-b border-border px-4 py-3"><h4 className="font-semibold">Planning horizon comparison</h4><p className="mt-1 text-xs text-muted-foreground">Choose the planning window that fits the business need. Longer horizons include more months and carry more uncertainty.</p></div><table className="w-full min-w-[560px] text-left text-sm"><thead><tr className="border-b border-border font-mono text-[10px] uppercase text-muted-foreground"><th className="p-3">Planning window</th><th className="p-3">Total forecast (PHP)</th><th className="p-3">Average / month</th><th className="p-3">Historical check</th></tr></thead><tbody>{selectedRun.horizonComparisons.map((comparison) => <tr key={comparison.horizon} className={comparison.selected ? 'border-b border-border/60 bg-primary/5' : 'border-b border-border/60'}><td className="p-3 font-semibold">{comparison.horizon} months{comparison.selected && <span className="ml-2 rounded-full bg-primary/10 px-2 py-1 text-[10px] uppercase text-primary">Selected</span>}</td><td className="p-3">{money(comparison.totalForecastRevenue)}</td><td className="p-3">{money(comparison.averageMonthlyForecastRevenue)}</td><td className="p-3">{comparison.evaluationAvailable ? `${comparison.metrics.testObservations} test months` : 'Not available'}</td></tr>)}</tbody></table><p className="px-4 py-3 text-xs text-muted-foreground">Use the previous-sales comparison above to see how the model performed against known sales.</p></div>}
          <aside role="note" aria-label="Forecast limitations" className="mt-4 flex items-start gap-3 rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 text-sm leading-6 text-amber-950"><Info aria-hidden="true" className="mt-1 size-4 shrink-0 text-amber-700" /><p>AI can make mistakes. Revenue forecasts are estimates based on limited historical sales data and may differ significantly from actual results. These predictions should be used as supplementary planning information, not as the sole basis for business decisions. Historical evaluation results do not guarantee the accuracy of future forecasts.</p></aside>
          <details className="mt-5 rounded-xl border border-border bg-secondary/20 px-4"><summary className="cursor-pointer py-3 text-sm font-semibold">View data and audit details</summary><div className="border-t border-border pb-3 pt-3">
            <p className="text-xs text-muted-foreground">Historical data points used: {selectedRun.trainingObservationCount} · Evaluation months: {selectedRun.testObservationCount} · Test period: {selectedRun.evaluationPeriodStart ?? '—'} to {selectedRun.evaluationPeriodEnd ?? '—'} · Zero-sales months excluded from the percentage score: {selectedRun.metrics.zeroActualObservations}</p>
          {selectedRun.testObservationCount === 0 && <p role="status" className="mt-2 text-xs text-muted-foreground">No valid chronological test fold was available for this saved run. Evaluation metrics are unavailable.</p>}
          {selectedRun.dataLimitationWarning && <p role="status" className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-sm text-amber-900">{selectedRun.dataLimitationWarning}</p>}
          {selectedRun.forecastVersion !== TEMPORAL_EVALUATION_VERSION && <p role="status" className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-sm text-amber-900">This is a preserved historical run from the earlier evaluation implementation. Its stored scores and predictions have not been overwritten and should not be interpreted as results from the current evaluation procedure.</p>}
          {selectedRun.missingMonths.length > 0 && <p className="mt-2 text-xs text-orange-800">Data quality: missing reported months were not filled with zero: {selectedRun.missingMonths.join(', ')}</p>}
          {selectedRun.sourceAudit ? <p className="mt-2 text-xs text-muted-foreground">Approved workbooks used: {selectedRun.sourceAudit.approvedWorkbooks}. System orders included: {selectedRun.sourceAudit.systemRowsIncluded}. Duplicate workbook rows excluded: {selectedRun.sourceAudit.duplicatesExcluded}. Workbook rows linked to counted orders: {selectedRun.sourceAudit.linkedImportRowsExcluded}. Workbook copies skipped: {selectedRun.sourceAudit.workbookCopiesExcluded}.</p> : <p className="mt-2 text-xs text-muted-foreground">This run predates approved-source tracking.</p>}
          {(selectedRun.overlapSystemMonthsExcluded ?? 0) > 0 && <p className="mt-2 text-xs text-orange-800">For overlapping imported/system months, imported revenue was used to avoid double-counting ({selectedRun.overlapMonthsUsingImportedOnly?.join(', ')}).</p>}
            <p className="mt-2 break-words text-xs text-muted-foreground">Model settings: {Object.entries(selectedRun.modelConfig).map(([key, value]) => `${key}=${value}`).join(' · ')}</p></div></details>
          <div className="mt-6 rounded-xl border border-border bg-background p-4"><div className="flex flex-wrap items-start justify-between gap-3"><div><h4 className="font-semibold">Sales and forecast timeline</h4><p className="mt-1 text-xs text-muted-foreground">Actual sales, back-tested forecasts, and future projections are shown together so the relationship is easy to compare.</p></div><div className="flex flex-wrap gap-3 text-[11px] text-muted-foreground"><span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-full bg-[#477b62]" /> Actual sales</span><span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-full bg-[#6d5bd0]" /> Back-tested forecast</span><span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-full bg-[#c47c35]" /> Future forecast</span></div></div><div className="mt-4 h-[360px] w-full">{chartData.length ? <ResponsiveContainer width="100%" height="100%"><LineChart data={chartData} margin={{ top: 12, right: 20, left: 8, bottom: 20 }}><CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" /><XAxis dataKey="period" interval="preserveStartEnd" tick={{ fontSize: 11 }} label={{ value: 'Month', position: 'insideBottom', offset: -4, fontSize: 12 }} /><YAxis tickFormatter={(value) => money(Number(value))} tick={{ fontSize: 11 }} width={96} label={{ value: 'Sales (PHP)', angle: -90, position: 'insideLeft', fontSize: 12 }} /><Tooltip formatter={(value) => money(value == null ? null : Number(value))} /><Legend wrapperStyle={{ paddingTop: 8 }} /><Line type="monotone" dataKey="actualRevenue" name="Actual sales" stroke="#477b62" strokeWidth={3} dot={{ r: 3 }} activeDot={{ r: 5 }} connectNulls={false} /><Line type="monotone" dataKey="validationForecastRevenue" name="Back-tested forecast" stroke="#6d5bd0" strokeWidth={2.5} strokeDasharray="4 3" dot={{ r: 3 }} activeDot={{ r: 5 }} connectNulls={false} /><Line type="monotone" dataKey="forecastRevenue" name="Future forecast" stroke="#c47c35" strokeWidth={2.5} strokeDasharray="8 4" dot={{ r: 3 }} activeDot={{ r: 5 }} connectNulls={false} /></LineChart></ResponsiveContainer> : <p className="flex h-full items-center justify-center rounded-lg border border-dashed border-border text-sm text-muted-foreground">No monthly chart data is available for this saved run.</p>}</div></div>
        </section>
         <details className="rounded-2xl border border-border bg-card p-6 sm:p-8"><summary className="cursor-pointer list-none font-serif text-2xl font-extrabold marker:hidden">View technical evaluation details</summary><div className="mt-4 border-t border-border pt-4"><section><h3 className="sr-only">Historical Evaluation Details</h3><p className="text-sm text-muted-foreground">This section shows how previous monthly forecasts compared with known sales. Each prediction uses only information available before the test month.</p>{xgboostEvaluation?.evaluationPredictions?.length ? <><p className="mt-3 text-xs text-muted-foreground">XGBoost was refitted for each of {xgboostEvaluation.evaluationExecution?.evaluationFolds ?? 0} one-step folds using the listed valid lag-row counts. Fallback used: {xgboostEvaluation.evaluationExecution?.fallbackUsed ? 'yes' : 'no'}{selectedRun.historicalEvaluationRecomputed ? ' · Details reproduced from saved monthly actuals.' : ''}</p><div className="mt-4 overflow-x-auto"><table className="w-full min-w-[950px] text-left text-sm"><thead><tr className="border-b border-border font-mono text-[10px] uppercase text-muted-foreground"><th className="p-3">Forecast starting point</th><th className="p-3">Planning window</th><th className="p-3">Month checked</th><th className="p-3">Actual sales (PHP)</th><th className="p-3">Forecast sales (PHP)</th><th className="p-3">Difference (PHP)</th><th className="p-3">Difference (%)</th></tr></thead><tbody>{xgboostEvaluation.evaluationPredictions.map((row) => <tr key={row.period} className="border-b border-border/60"><td className="p-3">{row.originPeriod ?? '—'}</td><td className="p-3">{row.horizon ?? 1} month</td><td className="p-3">{row.period}</td><td className="p-3">{money(row.actualRevenue)}</td><td className="p-3">{money(row.predictedRevenue)}</td><td className="p-3">{money(row.absoluteError)}</td><td className="p-3">{row.absolutePercentageError == null ? '—' : `${row.absolutePercentageError.toFixed(2)}%`}</td></tr>)}</tbody></table></div><h4 className="mt-6 font-semibold">Method comparison</h4><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm"><thead><tr className="border-b border-border font-mono text-[10px] uppercase text-muted-foreground"><th className="p-3">Method</th><th className="p-3">Average miss (PHP)</th><th className="p-3">Typical miss (%)</th><th className="p-3">Large-miss score (PHP)</th><th className="p-3">Test months</th><th className="p-3">Evaluation period</th></tr></thead><tbody>{selectedRun.oneStepEvaluation?.models.map((model) => <tr key={model.modelType} className="border-b border-border/60"><td className="p-3">{model.label}</td><td className="p-3">{money(model.metrics.mae)}</td><td className="p-3">{model.metrics.mape == null ? '—' : `${model.metrics.mape.toFixed(2)}%`}</td><td className="p-3">{money(model.metrics.rmse)}</td><td className="p-3">{model.metrics.testObservations}</td><td className="p-3">{model.evaluationPeriodStart ?? '—'} to {model.evaluationPeriodEnd ?? '—'}</td></tr>)}</tbody></table></div></> : <p className="mt-4 rounded-lg bg-secondary/40 px-4 py-3 text-sm text-muted-foreground">This saved run does not include detailed historical test rows. Create a new forecast run to record them.</p>}</section>
         <section className="mt-6"><h3 className="sr-only">Model comparison</h3><p className="text-sm text-muted-foreground">Methods are compared using the same historical test window. Lower error values indicate a closer match to previous sales.</p><div className="mt-4 overflow-x-auto"><table className="w-full min-w-[850px] text-left text-sm"><thead><tr className="border-b border-border font-mono text-[10px] uppercase text-muted-foreground"><th className="p-3">Method</th><th className="p-3">Average miss (PHP)</th><th className="p-3">Typical miss (%)</th><th className="p-3">Large-miss score (PHP)</th><th className="p-3">Test months</th><th className="p-3">Evaluation period</th></tr></thead><tbody>{selectedRun.modelComparisons.map((model) => <tr key={model.modelType} className="border-b border-border/60"><td className="p-3 font-semibold">{model.label}{model.selected && <span className="ml-2 rounded-full bg-secondary px-2 py-1 text-[10px]">Selected</span>}</td><td className="p-3">{money(model.metrics.mae)}</td><td className="p-3">{model.metrics.mape == null ? '—' : `${model.metrics.mape.toFixed(2)}%`}</td><td className="p-3">{money(model.metrics.rmse)}</td><td className="p-3">{model.metrics.testObservations}</td><td className="p-3">{model.evaluationPeriodStart ?? '—'} to {model.evaluationPeriodEnd ?? '—'}</td></tr>)}</tbody></table>{fixedOriginXgboostEvaluation?.evaluationPredictions?.length ? <p className="mt-3 text-xs text-muted-foreground">Fixed-origin test months: {fixedOriginXgboostEvaluation.evaluationPredictions.map((row) => `${row.period}: ${money(row.predictedRevenue)} forecast vs ${money(row.actualRevenue)} actual`).join(' · ')}</p> : null}</div></section></div></details>
      </> : loading ? <section className="rounded-2xl border border-dashed border-border p-8 text-center"><DatabaseLoading label="Loading revenue forecast history" /></section> : error ? null : <section className="rounded-2xl border border-dashed border-border p-8 text-center"><p className="font-serif text-xl font-bold">No forecasting records are available yet.</p><p className="mt-2 text-sm text-muted-foreground">At least 3 observed months are required to create a forecast. Calendar gaps remain visible and are never filled with invented zero-sales records.</p></section>}

      <section className="rounded-2xl border border-border bg-card p-6 sm:p-8"><div className="flex items-center justify-between gap-4"><div><p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">Saved runs</p><h3 className="mt-2 font-serif text-2xl font-extrabold">Revenue forecast history</h3></div><Button variant="outline" size="sm" disabled={loading} onClick={() => void refresh()}><RefreshCw size={14} /> Refresh</Button></div>{loading ? <DatabaseLoading className="mt-5" label="Loading saved forecasts" /> : error && revenueRuns.length === 0 ? null : revenueRuns.length === 0 ? <p className="mt-4 text-sm text-muted-foreground">No saved revenue runs. Older quantity forecasts remain preserved in the database and are not presented as revenue.</p> : <div className="mt-4 space-y-2">{revenueRuns.map((run) => <button key={run.id} type="button" onClick={() => setSelectedRunId(run.id)} aria-pressed={run.id === selectedRun.id} className={`w-full rounded-lg border p-3 text-left ${run.id === selectedRun.id ? 'border-primary bg-secondary/40' : 'border-border'}`}><span className="font-semibold">{formatDate(run.createdAt)} · {run.forecastHorizon} months</span><span className="mt-1 block text-xs text-muted-foreground">{run.historicalStartDate ?? '—'} to {run.historicalEndDate ?? '—'} · {money(run.metrics.mae)} MAE · {run.testObservationCount} test observations</span></button>)}</div>}</section>
    </div>
  </AppShell>;
}
