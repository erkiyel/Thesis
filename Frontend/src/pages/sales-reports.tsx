import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { AppShell } from '@/components/app-shell';
import { DatabaseLoading } from '@/components/database-loading';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { apiRequest, formatCurrency } from '@/lib/api';

const periods = ['daily', 'weekly', 'monthly', 'yearly'] as const;
const manilaDate = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Manila', dateStyle: 'short' });
const fullDate = new Intl.DateTimeFormat('en-PH', { timeZone: 'UTC', dateStyle: 'medium' });
const month = new Intl.DateTimeFormat('en-PH', { timeZone: 'UTC', month: 'long', year: 'numeric' });

type SalesTotals = { orderCount: number; totalSales: number };
type SalesReport = SalesTotals & {
  startDate: string;
  endDate: string;
  averageOrderValue: number;
  breakdown: (SalesTotals & { date: string })[];
};

function displayDate(date: string, formatter = fullDate) {
  return formatter.format(new Date(`${date}T00:00:00Z`));
}

export default function SalesReportsPage({ role }: { role: 'admin' | 'manager' }) {
  const today = manilaDate.format(new Date());
  const [period, setPeriod] = useState<(typeof periods)[number]>('daily');
  const [date, setDate] = useState(today);
  const validDate = Boolean(date && date >= '0001-01-01' && date <= today);
  const { data: report, error, isFetching, refetch } = useQuery({
    queryKey: ['sales-report', role, period, date],
    queryFn: ({ signal }) => apiRequest<SalesReport>(`/sales-reports?${new URLSearchParams({ period, date })}`, { signal, cache: 'no-store' }),
    enabled: validDate,
    retry: false,
  });

  return (
    <AppShell role={role} title="Sales reports" eyebrow={role === 'admin' ? 'Operations workspace' : 'Manager workspace'}>
      <section className="page-enter space-y-6">
        <p className="text-sm text-muted-foreground">
          Sales include paid and delivered website orders, grouped by the date the order was placed in Philippine time. Weeks run Monday to Sunday.
        </p>
        <div className="flex flex-wrap items-end gap-4">
          <fieldset>
            <legend className="mb-2 text-sm font-medium">Report period</legend>
            <div className="flex flex-wrap gap-2">
              {periods.map((value) => (
                <Button key={value} type="button" variant={period === value ? 'default' : 'outline'} className="capitalize"
                  aria-pressed={period === value} onClick={() => setPeriod(value)}>{value}</Button>
              ))}
            </div>
          </fieldset>
          <div>
            <Label htmlFor="sales-report-date" className="mb-2 block">Date within period</Label>
            <Input id="sales-report-date" type="date" min="0001-01-01" max={today}
              value={date} onChange={(event) => setDate(event.target.value)} />
          </div>
        </div>

        {!validDate ? <p className="text-sm text-muted-foreground">Choose a date up to today.</p>
          : error ? (
            <div className="space-y-3 rounded-xl border border-destructive/25 p-4">
              <p className="text-sm text-destructive" role="alert">{error.message}</p>
              <Button type="button" variant="outline" onClick={() => void refetch()} disabled={isFetching}>Retry</Button>
            </div>
          ) : !report ? <DatabaseLoading label="Loading sales report" /> : (
            <div className="space-y-4" aria-busy={isFetching}>
              <h2 className="font-serif text-2xl font-extrabold">
                {displayDate(report.startDate)}
                {report.startDate !== report.endDate && ` – ${displayDate(report.endDate)}`}
              </h2>
              <dl className="grid gap-3 sm:grid-cols-3">
                {[
                  ['Total sales', formatCurrency(report.totalSales)],
                  ['Completed orders', report.orderCount.toLocaleString('en-PH')],
                  ['Average order value', formatCurrency(report.averageOrderValue)],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-xl border border-border bg-card p-4">
                    <dt className="text-sm text-muted-foreground">{label}</dt>
                    <dd className="mt-2 text-2xl font-semibold tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
              {report.orderCount === 0 && <p className="text-sm text-muted-foreground">No paid and delivered orders were placed in this period.</p>}
              {period !== 'daily' && (
                <div className="overflow-x-auto rounded-xl border border-border bg-card">
                  <table className="w-full text-sm">
                    <caption className="px-4 py-3 text-left font-semibold">{period === 'yearly' ? 'Sales by month' : 'Sales by day'}</caption>
                    <thead className="bg-muted/50">
                      <tr>
                        <th scope="col" className="px-4 py-3 text-left">{period === 'yearly' ? 'Month' : 'Date'}</th>
                        <th scope="col" className="px-4 py-3 text-right">Orders</th>
                        <th scope="col" className="px-4 py-3 text-right">Sales</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {report.breakdown.map((row) => (
                        <tr key={row.date}>
                          <th scope="row" className="px-4 py-2 text-left font-medium">{displayDate(row.date, period === 'yearly' ? month : fullDate)}</th>
                          <td className="px-4 py-2 text-right tabular-nums">{row.orderCount.toLocaleString('en-PH')}</td>
                          <td className="px-4 py-2 text-right tabular-nums">{formatCurrency(row.totalSales)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
      </section>
    </AppShell>
  );
}
