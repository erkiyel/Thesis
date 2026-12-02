import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { lazy, Suspense } from 'react';
import {
  ImagePlus,
  PackageCheck,
  Pencil,
  Plus,
  Trash2,
  ShoppingCart,
  Stethoscope,
  Truck,
} from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import { DatabaseLoading } from '@/components/database-loading';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '@/components/ui/alert-dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Link } from 'wouter';
import { apiRequest, formatCurrency, formatDate, type Medicine, type Order } from '@/lib/api';
import { requireApiArray } from '@/lib/api-base';
import { ORDER_STATUSES } from '@/lib/order-status';
import { isCompletedOrder } from '@/lib/order-utils';
import { classifyInventory, DEFAULT_INVENTORY_ALERT_SETTINGS, getInventoryAlertSettings, INVENTORY_ALERT_SETTINGS_KEY, type InventoryAlertSettings } from '@/lib/inventory-alerts';

const ForecastDashboard = lazy(() => import('@/pages/revenue-forecast-dashboard'));

function ErrorNotice({ message }: { message: string }) {
  return message ? <div className="rounded-lg border border-destructive/25 bg-destructive/5 px-4 py-3 text-sm text-destructive" role="alert">{message}</div> : null;
}

function StatusPill({ value }: { value: string }) {
  return <span className="inline-flex items-center justify-center rounded-full bg-secondary px-2.5 py-1 text-center text-xs font-semibold capitalize text-foreground">{value.replaceAll('_', ' ')}</span>;
}

function medicineCategoryKey(medicine: Medicine) {
  return medicine.category ? `category:${medicine.category.toLocaleLowerCase('en-PH')}` : 'uncategorized';
}

function MedicineCategoryFilter({ medicines, value, onChange }: { medicines: Medicine[]; value: string; onChange: (value: string) => void }) {
  const options = medicineCategories(medicines);
  return (
    <label className="flex flex-wrap items-center gap-2 text-sm font-medium">
      Category
      <select value={value} onChange={(event) => onChange(event.target.value)} className="h-9 max-w-full rounded-md border border-input bg-background px-3 text-sm">
        <option value="">All categories</option>
        {options.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
        {(value === 'uncategorized' || medicines.some((medicine) => !medicine.category)) && <option value="uncategorized">Uncategorized</option>}
        {value.startsWith('category:') && !options.some(([key]) => key === value) && (
          <option value={value}>{value.slice('category:'.length)}</option>
        )}
      </select>
    </label>
  );
}

function medicineCategories(medicines: Medicine[]) {
  const categories = new Map<string, string>();
  for (const medicine of medicines) {
    if (medicine.category) categories.set(medicineCategoryKey(medicine), medicine.category);
  }
  return [...categories].sort(([, a], [, b]) => a.localeCompare(b, 'en-PH'));
}

type AdminPageView = 'home' | 'inventory' | 'orders';

export function AdminDashboardPage({ view = 'home', role = 'admin' }: { view?: AdminPageView; role?: 'admin' | 'manager' }) {
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  async function refresh() {
    setLoading(true);
    try {
      setError('');
      if (view === 'orders') setOrders(await apiRequest<Order[]>('/orders'));
      else if (view === 'inventory') setMedicines(requireApiArray<Medicine>(await apiRequest<unknown>('/medicines'), '/medicines'));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to load the admin workspace.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void refresh(); }, [view]);

  const archivedOrders = orders.filter((order) => order.status === 'delivered' && order.payment?.status === 'paid');
  const activeOrders = orders.filter((order) => !(order.status === 'delivered' && order.payment?.status === 'paid'));

  async function updateOrder(orderId: string, data: Record<string, unknown>) {
    const updated = await apiRequest<Order>(`/admin/orders/${encodeURIComponent(orderId)}`, { method: 'PATCH', body: JSON.stringify(data) });
    setOrders((current) => current.map((order) => order.id === orderId ? updated : order));
    return updated;
  }

  if (view === 'home') return <Suspense fallback={<div className="p-8 text-sm text-muted-foreground">Loading forecasting dashboard…</div>}><ForecastDashboard role={role} /></Suspense>;

  return (
    <AppShell role={role} title={view === 'inventory' ? 'Medicine inventory' : 'Orders & tracking'} eyebrow={role === 'admin' ? 'Operations workspace' : 'Manager workspace'}>
      <div className="page-enter space-y-8">
        <div>
          <h2 className="mt-3 font-serif text-4xl font-extrabold tracking-[-0.045em]">{view === 'inventory' ? 'Manage medicine inventory.' : 'Keep every order moving.'}</h2>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">{view === 'inventory' ? 'Add and update medicine details, prices, stock, availability, and images.' : 'Review payment records and update order status and package tracking.'}</p>
        </div>
        <ErrorNotice message={error} />
        {view === 'inventory' && <AdminInventory medicines={medicines} loading={loading} loadError={error} onChanged={refresh} readOnly={role === 'manager'} />}
        {view === 'orders' && <section className="rounded-2xl border border-border bg-card p-6 sm:p-8" id="orders">
          <div className="flex items-start gap-4"><span className="flex size-10 items-center justify-center rounded-xl bg-secondary text-primary"><Truck size={18} /></span><div><h3 className="font-serif text-2xl font-extrabold">Orders & package tracking</h3></div></div>
          {loading ? <DatabaseLoading className="mt-5" label="Loading orders" /> : error ? null : orders.length === 0 ? <p className="mt-8 rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">No orders have been placed yet.</p> : <>
            <div className="mt-8">
              <h4 className="font-semibold">Active orders</h4>
              {activeOrders.length === 0 ? <p className="mt-3 rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">There are no active orders.</p> : <div className="mt-4 space-y-4">{activeOrders.map((order) => <AdminOrderRow key={order.id} order={order} onUpdate={updateOrder} />)}</div>}
            </div>
            <div className="mt-10 border-t border-border pt-8">
              <h4 className="font-semibold">Paid and delivered archive</h4>
              <p className="mt-1 text-sm text-muted-foreground">Orders appear here only after payment is marked paid and delivery is complete.</p>
              {archivedOrders.length === 0 ? <p className="mt-4 rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">No paid and delivered orders to archive yet.</p> : <div className="mt-4 space-y-4">{archivedOrders.map((order) => <ArchivedOrder key={order.id} order={order} />)}</div>}
            </div>
          </>}
        </section>}
      </div>
    </AppShell>
  );
}

function AdminInventory({ medicines, loading, loadError, onChanged, readOnly = false }: { medicines: Medicine[]; loading: boolean; loadError: string; onChanged: () => Promise<void>; readOnly?: boolean }) {
  const emptyForm = { name: '', category: '', price: '', stockQuantity: '0', expirationDate: '', isAvailable: true };
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [image, setImage] = useState<File | null>(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Medicine | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [alertSettings, setAlertSettings] = useState<InventoryAlertSettings>(() => getInventoryAlertSettings());
  const [inventoryFilter, setInventoryFilter] = useState('all');
  const [categoryFilter, setCategoryFilter] = useState('');
  const classifiedAlerts = useMemo(() => classifyInventory(medicines, alertSettings), [medicines, alertSettings]);
  const alertsById = useMemo(() => new Map(classifiedAlerts.map((entry) => [entry.medicine.id, entry])), [classifiedAlerts]);
  const filteredMedicines = medicines.filter((medicine) => {
    if (categoryFilter && medicineCategoryKey(medicine) !== categoryFilter) return false;
    if (readOnly) return true;
    if (inventoryFilter === 'all') return true;
    const alert = alertsById.get(medicine.id);
    return inventoryFilter === alert?.stockClass || inventoryFilter === alert?.expiryClass;
  });

  useEffect(() => {
    try { localStorage.setItem(INVENTORY_ALERT_SETTINGS_KEY, JSON.stringify(alertSettings)); } catch {}
    window.dispatchEvent(new Event('jacdash-inventory-alert-settings-updated'));
  }, [alertSettings]);

  function edit(medicine: Medicine) {
    setEditingId(medicine.id);
    setForm({ name: medicine.name, category: medicine.category ?? '', price: String(medicine.price), stockQuantity: String(medicine.stockQuantity), expirationDate: medicine.expirationDate?.slice(0, 10) ?? '', isAvailable: medicine.isAvailable });
    setMessage('');
    setError('');
  }

  function reset() { setEditingId(null); setForm(emptyForm); setImage(null); }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage(''); setError('');
    const name = form.name.trim();
    if (!name || name.length > 160) { setError('Enter a medicine name up to 160 characters.'); return; }
    if (!/^[0-9]+(?:\.[0-9]{1,2})?$/.test(form.price) || !Number.isFinite(Number(form.price)) || Number(form.price) > 1_000_000_000) { setError('Enter a nonnegative price with up to two decimal places.'); return; }
    if (!/^[0-9]+$/.test(form.stockQuantity) || !Number.isSafeInteger(Number(form.stockQuantity)) || Number(form.stockQuantity) > 1_000_000_000) { setError('Enter a nonnegative whole-number stock quantity.'); return; }
    if (!editingId && !image) {
      setError('Please upload a product image before adding this medicine.');
      return;
    }
    if (image && (!['image/jpeg', 'image/png', 'image/webp'].includes(image.type) || image.size < 1 || image.size > 5 * 1024 * 1024)) { setError('Choose a non-empty JPG, PNG, or WebP image up to 5 MB.'); return; }
    setSaving(true);
    const data = new FormData();
    Object.entries({ ...form, name }).forEach(([key, value]) => data.append(key, String(value)));
    if (image) data.append('image', image);
    try {
      await apiRequest<Medicine>(editingId ? `/admin/medicines/${editingId}` : '/admin/medicines', { method: 'POST', body: data });
      setMessage(editingId ? 'Medicine updated.' : 'Medicine added to inventory.');
      reset();
      await onChanged();
      window.dispatchEvent(new Event('jacdash-inventory-updated'));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to save the medicine.');
    } finally { setSaving(false); }
  }

  async function deleteMedicine() {
    if (!deleteTarget) return;
    const target = deleteTarget;
    setDeletingId(target.id);
    setError(''); setMessage('');
    try {
      await apiRequest<{ id: string; deleted: boolean }>(`/admin/medicines/${encodeURIComponent(target.id)}`, { method: 'DELETE' });
      if (editingId === target.id) reset();
      setDeleteTarget(null);
      setMessage(`${target.name} was deleted.`);
      await onChanged();
      window.dispatchEvent(new Event('jacdash-inventory-updated'));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to delete this medicine.');
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <section className="rounded-2xl border border-border bg-card p-6 sm:p-8" id="inventory">
      <div className="flex items-start gap-4"><span className="flex size-10 items-center justify-center rounded-xl bg-secondary text-primary"><Stethoscope size={18} /></span><div><h3 className="font-serif text-2xl font-extrabold">Medicine inventory</h3></div></div>
      {!readOnly && <div className="mt-5 grid gap-3 rounded-lg border border-border bg-secondary/20 p-4 sm:grid-cols-2">
        <label className="grid gap-1 text-xs font-medium">Low-stock threshold (units)<Input type="number" min="0" max="1000000" step="1" value={alertSettings.lowStockThreshold} onChange={(event) => setAlertSettings((current) => ({ ...current, lowStockThreshold: Math.max(0, Math.min(1000000, Math.floor(Number(event.target.value) || 0))) }))} /></label>
        <label className="grid gap-1 text-xs font-medium">Expiration warning window (days)<Input type="number" min="1" max="3650" step="1" value={alertSettings.expiryWarningDays} onChange={(event) => setAlertSettings((current) => ({ ...current, expiryWarningDays: Math.max(1, Math.min(3650, Math.floor(Number(event.target.value) || 1))) }))} /></label>
        <p className="text-xs text-muted-foreground sm:col-span-2">Defaults: {DEFAULT_INVENTORY_ALERT_SETTINGS.lowStockThreshold} units and {DEFAULT_INVENTORY_ALERT_SETTINGS.expiryWarningDays} days. These preferences are saved in this browser. Expired stock is blocked from new orders.</p>
      </div>}
      <div className={`mt-8 grid gap-8 ${readOnly ? '' : 'xl:grid-cols-[340px_minmax(0,1fr)]'}`}>
        {!readOnly && <form onSubmit={submit} className="space-y-4 rounded-xl border border-border bg-secondary/30 p-5">
          <div className="flex items-center justify-between"><p className="font-semibold">{editingId ? 'Edit medicine' : 'Add medicine'}</p>{editingId && <Button type="button" variant="ghost" size="sm" onClick={reset}>Cancel</Button>}</div>
          <div className="space-y-2"><Label htmlFor="medicine-name">Medicine name</Label><Input id="medicine-name" required maxLength={160} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Amoxicillin 500mg" /></div>
          <div className="space-y-2">
            <Label htmlFor="medicine-category">Category (optional)</Label>
            <Input id="medicine-category" list="medicine-category-options" maxLength={80}
              placeholder="Choose or type a category" value={form.category}
              onChange={(event) => setForm({ ...form, category: event.target.value })} />
            <datalist id="medicine-category-options">
              {medicineCategories(medicines).map(([key, name]) => <option key={key} value={name} />)}
            </datalist>
          </div>
          <div className="grid grid-cols-2 gap-3"><div className="space-y-2"><Label htmlFor="medicine-price">Price (PHP)</Label><Input id="medicine-price" required type="number" min="0" max="1000000000" step="0.01" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} /></div><div className="space-y-2"><Label htmlFor="medicine-stock">Stock</Label><Input id="medicine-stock" required type="number" min="0" max="1000000000" step="1" value={form.stockQuantity} onChange={(e) => setForm({ ...form, stockQuantity: e.target.value })} /></div></div>
          <div className="space-y-2"><Label htmlFor="medicine-expiration">Expiration date (optional)</Label><Input id="medicine-expiration" type="date" value={form.expirationDate} onChange={(e) => setForm({ ...form, expirationDate: e.target.value })} /></div>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.isAvailable} onChange={(e) => setForm({ ...form, isAvailable: e.target.checked })} /> Available for clients</label>
          <label className="flex cursor-pointer items-center gap-2 rounded-md border border-dashed border-border p-3 text-xs text-muted-foreground"><ImagePlus size={16} />{image ? image.name : editingId ? 'Change product image (optional)' : 'Upload product image (required)'}<input type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" onChange={(e) => setImage(e.target.files?.[0] ?? null)} /></label>
          {!editingId && <p className="text-xs text-muted-foreground">A product image is required to add a medicine. Use JPG, PNG, or WebP, up to 5 MB.</p>}
          {loadError && <ErrorNotice message={loadError} />}{error && <ErrorNotice message={error} />}{message && <p className="rounded-lg bg-emerald-600/10 px-3 py-2 text-sm text-emerald-700">{message}</p>}
          <Button type="submit" disabled={saving} className="w-full">{saving ? 'Saving…' : editingId ? 'Save changes' : 'Add medicine'} <Plus size={16} /></Button>
        </form>}
        <div className="overflow-x-auto">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <MedicineCategoryFilter medicines={medicines} value={categoryFilter} onChange={setCategoryFilter} />
            {!readOnly && <select aria-label="Filter inventory warnings" value={inventoryFilter} onChange={(event) => setInventoryFilter(event.target.value)} className="h-9 rounded-md border border-input bg-background px-3 text-xs"><option value="all">All medicines</option><option value="low_stock">Low stock</option><option value="out_of_stock">Out of stock</option><option value="expiring_soon">Expiring soon</option><option value="expired">Expired</option></select>}
          </div>
          {loading ? <DatabaseLoading label="Loading inventory" /> : loadError ? null : medicines.length === 0 ? <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">No medicines have been added.</div> : filteredMedicines.length === 0 ? <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">No medicines match this filter.</div> : <table className="w-full min-w-[820px] text-left text-sm"><thead><tr className="border-b border-border font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground"><th className="pb-3 pr-3">Image</th><th className="pb-3 pr-3">Medicine</th><th className="pb-3 pr-3">Price</th><th className="pb-3 pr-3">Stock</th><th className="pb-3 pr-3">Availability</th><th className="pb-3 pr-3">Expiration</th><th /></tr></thead><tbody>{filteredMedicines.map((medicine) => {
            const alert = readOnly ? undefined : alertsById.get(medicine.id);
            return <tr key={medicine.id} className="border-b border-border/70 last:border-0"><td className="py-3 pr-3"><MedicineImage imageUrl={medicine.imageUrl} name={medicine.name} className="size-16" /></td><td className="py-4 pr-3 font-semibold">{medicine.name}<p className="text-xs font-normal text-muted-foreground">{medicine.category ?? 'Uncategorized'}</p><div className="mt-1 flex flex-wrap gap-1">{alert?.stockClass === 'out_of_stock' && <span className="rounded-full bg-destructive/10 px-2 py-0.5 text-[10px] text-destructive">Out of stock</span>}{alert?.stockClass === 'low_stock' && <span className="rounded-full bg-orange-500/10 px-2 py-0.5 text-[10px] text-orange-700">Low stock</span>}{alert?.expiryClass === 'expired' && <span className="rounded-full bg-destructive/10 px-2 py-0.5 text-[10px] text-destructive">Expired</span>}{alert?.expiryClass === 'expiring_soon' && <span className="rounded-full bg-orange-500/10 px-2 py-0.5 text-[10px] text-orange-700">Expiring soon</span>}</div></td><td className="py-4 pr-3">{formatCurrency(medicine.price)}</td><td className="py-4 pr-3">{medicine.stockQuantity}</td><td className="py-4 pr-3"><StatusPill value={medicine.isAvailable && medicine.stockQuantity > 0 ? 'available' : 'unavailable'} /></td><td className="py-4 pr-3">{medicine.expirationDate ? <span>{formatDate(medicine.expirationDate)}{alert?.daysUntilExpiry != null && <small className="mt-1 block text-muted-foreground">{alert.daysUntilExpiry < 0 ? `${Math.abs(alert.daysUntilExpiry)} days expired` : `${alert.daysUntilExpiry} days left`}</small>}</span> : 'Not recorded'}</td><td className="py-4 text-right">{!readOnly && <><Button variant="ghost" size="sm" onClick={() => edit(medicine)}><Pencil size={15} /> Edit</Button><Button variant="ghost" size="sm" disabled={deletingId === medicine.id} onClick={() => setDeleteTarget(medicine)}><Trash2 size={15} /> {deletingId === medicine.id ? 'Deleting…' : 'Delete'}</Button></>}</td></tr>;
          })}</tbody></table>}
        </div>
      </div>
      {!readOnly && <AlertDialog open={!!deleteTarget} onOpenChange={(open) => { if (!open && deletingId === null) setDeleteTarget(null); }}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete {deleteTarget?.name}?</AlertDialogTitle>
            <AlertDialogDescription>This removes the medicine from inventory. Medicines referenced by orders or forecasts cannot be deleted, so their history remains intact.</AlertDialogDescription>
          </AlertDialogHeader>
          {error && <ErrorNotice message={error} />}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deletingId !== null}>Cancel</AlertDialogCancel>
            <AlertDialogAction disabled={deletingId !== null} onClick={(event) => { event.preventDefault(); void deleteMedicine(); }}>{deletingId ? 'Deleting…' : 'Delete medicine'}</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>}
    </section>
  );
}

function ArchivedOrder({ order }: { order: Order }) {
  return <article className="rounded-xl border border-border bg-secondary/20 p-5">
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">Order {order.id.slice(0, 8)}</p>
        <p className="mt-2 font-semibold">{formatCurrency(order.total)} · {formatDate(order.createdAt)}</p>
        <div className="mt-2 flex flex-wrap gap-2">{order.items.map((item) => <span key={item.id} className="rounded-md bg-secondary px-2 py-1 text-xs">{item.medicineName} × {item.quantity}</span>)}</div>
      </div>
      <div className="flex gap-2"><StatusPill value={order.payment?.status ?? 'unpaid'} /><StatusPill value={order.status} /></div>
    </div>
    <div className="mt-5 border-t border-border pt-4">
      <p className="text-sm font-semibold">Package tracking history</p>
      {order.tracking.length ? <ol className="mt-3 space-y-3">{order.tracking.map((event) => <li key={event.id} className="flex gap-3 text-sm"><span className="mt-1 size-2 shrink-0 rounded-full bg-primary" /><div><p className="font-medium capitalize">{event.status.replaceAll('_', ' ')}{event.location ? ` · ${event.location}` : ''}</p><p className="text-xs text-muted-foreground">{event.notes || 'Package update recorded'} · {formatDate(event.createdAt)}{event.estimatedDelivery ? ` · ETA ${formatDate(event.estimatedDelivery)}` : ''}</p></div></li>)}</ol> : <p className="mt-2 text-sm text-muted-foreground">No tracking updates have been recorded for this order.</p>}
    </div>
  </article>;
}

function MedicineImage({ imageUrl, name, className }: { imageUrl: string | null; name: string; className: string }) {
  return imageUrl
    ? <img src={imageUrl} alt={name} className={`${className} rounded-xl bg-secondary object-contain`} />
    : <div role="img" aria-label={`${name}: no product image`} className={`${className} flex items-center justify-center rounded-xl bg-secondary text-primary`}><Stethoscope size={20} /></div>;
}

function AdminOrderRow({ order, onUpdate }: { order: Order; onUpdate: (id: string, data: Record<string, unknown>) => Promise<Order> }) {
  const [status, setStatus] = useState(order.status);
  const [paymentStatus, setPaymentStatus] = useState(order.payment?.status ?? 'unpaid');
  const [location, setLocation] = useState(order.tracking[0]?.location ?? '');
  const [estimatedDelivery, setEstimatedDelivery] = useState(order.tracking[0]?.estimatedDelivery?.slice(0, 10) ?? '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function save() {
    setBusy(true); setError('');
    try { await onUpdate(order.id, { status, paymentStatus, location, estimatedDelivery: estimatedDelivery || null }); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Unable to update this order.'); }
    finally { setBusy(false); }
  }
  return <article className="rounded-xl border border-border p-5"><div className="flex flex-wrap items-start justify-between gap-4"><div><p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">Order {order.id.slice(0, 8)}</p><p className="mt-2 font-semibold">{formatCurrency(order.total)} · {formatDate(order.createdAt)}</p><div className="mt-2 flex flex-wrap gap-2">{order.items.map((item) => <span key={item.id} className="rounded-md bg-secondary px-2 py-1 text-xs">{item.medicineName} × {item.quantity}</span>)}</div></div><StatusPill value={order.status} /></div><div className="mt-5 grid gap-3 md:grid-cols-4"><select value={status} onChange={(e) => setStatus(e.target.value)} className="h-10 rounded-md border border-input bg-background px-3 text-sm">{ORDER_STATUSES.map((option) => <option key={option}>{option}</option>)}</select><select value={paymentStatus} onChange={(e) => setPaymentStatus(e.target.value)} className="h-10 rounded-md border border-input bg-background px-3 text-sm"><option value="unpaid">Payment unpaid</option><option value="pending">Payment pending</option><option value="paid">Payment paid</option><option value="refunded">Refunded</option></select><Input value={location} maxLength={160} onChange={(e) => setLocation(e.target.value)} placeholder="Current location" /><Input type="date" value={estimatedDelivery} onChange={(e) => setEstimatedDelivery(e.target.value)} /></div>{error && <div className="mt-3"><ErrorNotice message={error} /></div>}<div className="mt-3 flex justify-end"><Button size="sm" disabled={busy} onClick={() => void save()}>{busy ? 'Updating…' : 'Update order & tracking'} <PackageCheck size={15} /></Button></div>{order.tracking.length > 0 && <div className="mt-4 border-t border-border pt-4 text-xs text-muted-foreground">Latest update: {order.tracking[0].status} · {order.tracking[0].location || 'Location pending'} · {formatDate(order.tracking[0].createdAt)}</div>}</article>;
}

type ClientPageView = 'home' | 'catalogue' | 'tracking' | 'history';

export function ClientCataloguePage({ view = 'catalogue' }: { view?: ClientPageView }) {
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [cart, setCart] = useState<Record<string, number>>({});
  const [categoryFilter, setCategoryFilter] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('cash');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  async function refresh(showLoading = true) {
    if (showLoading) setLoading(true);
    setError('');
    try {
      const nextMedicines = view === 'home' || view === 'catalogue' ? requireApiArray<Medicine>(await apiRequest<unknown>('/medicines'), '/medicines') : [];
      const nextOrders = view === 'tracking' || view === 'history' ? await apiRequest<Order[]>('/orders') : [];
      setMedicines(nextMedicines); setOrders(nextOrders);
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Unable to load the page data.'); }
    finally { if (showLoading) setLoading(false); }
  }
  useEffect(() => { void refresh(); }, [view]);
  const cartLines = useMemo(() => medicines.filter((medicine) => cart[medicine.id]).map((medicine) => ({ medicine, quantity: cart[medicine.id] })), [cart, medicines]);
  const total = cartLines.reduce((sum, line) => sum + line.medicine.price * line.quantity, 0);

  async function checkout() {
    setBusy(true); setMessage(''); setError('');
    try {
      await apiRequest<Order>('/orders', { method: 'POST', body: JSON.stringify({ paymentMethod, items: cartLines.map(({ medicine, quantity }) => ({ medicineId: medicine.id, quantity })) }) });
      setCart({}); setMessage('Order placed successfully. Your package updates will appear below.'); await refresh(false);
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Unable to place the order.'); } finally { setBusy(false); }
  }

  if (view === 'home') {
    const available = medicines.filter((medicine) => medicine.isAvailable && medicine.stockQuantity > 0);
    return <AppShell role="client" title="Client home" eyebrow="Client workspace"><div className="page-enter space-y-8"><div><p className="font-mono text-[10px] uppercase tracking-[0.18em] text-primary">Medicine catalogue</p><h2 className="mt-3 font-serif text-4xl font-extrabold tracking-[-0.045em]">Welcome to Jacdash.</h2><p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">Browse medicines available for ordering and follow your packages from the navigation.</p></div><ErrorNotice message={error} /><section className="rounded-2xl border border-border bg-card p-6 sm:p-8"><div className="flex flex-wrap items-center justify-between gap-4"><div><p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">Available products</p><p className="mt-2 font-serif text-3xl font-extrabold">{loading || error ? '—' : available.length}</p></div><Link href="/client/catalogue" className="inline-flex h-10 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground">Open ordering</Link></div>{loading ? <DatabaseLoading className="mt-5" label="Loading available products" /> : !error && available.length > 0 && <div className="mt-6 grid gap-3 sm:grid-cols-2">{available.slice(0, 4).map((medicine) => <article key={medicine.id} className="rounded-xl border border-border p-4"><p className="font-semibold">{medicine.name}</p><p className="mt-1 text-xs text-muted-foreground">{formatCurrency(medicine.price)} · {medicine.stockQuantity} in stock</p></article>)}</div>}</section></div></AppShell>;
  }

  if (view === 'tracking' || view === 'history') {
    const records = view === 'tracking'
      ? orders.filter((order) => !isCompletedOrder(order))
      : orders.filter(isCompletedOrder);
    return <AppShell role="client" title={view === 'tracking' ? 'Package tracking' : 'Purchase history'} eyebrow="Client workspace"><div className="page-enter space-y-8"><div><p className="font-mono text-[10px] uppercase tracking-[0.18em] text-primary">Client orders</p><h2 className="mt-3 font-serif text-4xl font-extrabold tracking-[-0.045em]">{view === 'tracking' ? 'Follow your packages.' : 'Past purchases.'}</h2><p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">{view === 'tracking' ? 'Current orders stay here until they are both paid and delivered.' : 'Paid and delivered orders, with their complete package tracking history.'}</p></div><ErrorNotice message={error} />{loading ? <DatabaseLoading label={view === 'tracking' ? 'Loading package tracking' : 'Loading purchase history'} /> : error ? null : records.length === 0 ? <p className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">{view === 'tracking' ? 'There are no orders awaiting both payment and delivery.' : 'There are no paid and delivered orders yet.'}</p> : <div className="space-y-4">{records.map((order) => <article key={order.id} className="rounded-xl border border-border bg-card p-5"><div className="flex flex-wrap justify-between gap-3"><div><p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">Order {order.id.slice(0, 8)} · {formatDate(order.createdAt)}</p><p className="mt-2 font-semibold">{formatCurrency(order.total)} · {order.payment?.method?.toUpperCase() ?? 'PAYMENT'} <span className="ml-2 text-xs font-normal text-muted-foreground">{order.payment?.status ?? 'unpaid'}</span></p></div><StatusPill value={order.status} /></div><div className="mt-4 flex flex-wrap gap-2">{order.items.map((item) => <span key={item.id} className="rounded-md bg-secondary px-2 py-1 text-xs">{item.medicineName} × {item.quantity}</span>)}</div><div className="mt-5 border-t border-border pt-4"><p className="text-sm font-semibold">Package tracking history</p>{order.tracking.length > 0 ? <ol className="mt-3 space-y-2">{order.tracking.map((event) => <li key={event.id} className="flex gap-3 text-sm"><span className="mt-1 size-2 shrink-0 rounded-full bg-primary" /><div><p className="font-semibold capitalize">{event.status.replaceAll('_', ' ')}{event.location ? ` · ${event.location}` : ''}</p><p className="text-xs text-muted-foreground">{event.notes || 'Package update recorded'} · {formatDate(event.createdAt)}{event.estimatedDelivery ? ` · ETA ${formatDate(event.estimatedDelivery)}` : ''}</p></div></li>)}</ol> : <p className="mt-2 text-sm text-muted-foreground">No tracking updates have been recorded yet.</p>}</div></article>)}</div>}</div></AppShell>;
  }

  const filteredMedicines = categoryFilter ? medicines.filter((medicine) => medicineCategoryKey(medicine) === categoryFilter) : medicines;
  return <AppShell role="client" title="Medicine catalogue" eyebrow="Client workspace"><div className="page-enter space-y-8"><div><p className="font-mono text-[10px] uppercase tracking-[0.18em] text-primary">Medicine catalogue</p><h2 className="mt-3 font-serif text-4xl font-extrabold tracking-[-0.045em]">Order what you need.</h2><p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">Browse medicines, choose a payment method, and follow every order through delivery.</p></div><ErrorNotice message={error} />{message && <div className="rounded-lg border border-emerald-600/25 bg-emerald-600/5 px-4 py-3 text-sm text-emerald-700">{message}</div>}<div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_340px]"><section className="grid gap-4 sm:grid-cols-2">
    {!loading && !error && medicines.length > 0 && <div className="col-span-full"><MedicineCategoryFilter medicines={medicines} value={categoryFilter} onChange={setCategoryFilter} /></div>}
    {loading ? <div className="col-span-full"><DatabaseLoading label="Loading medicines" /></div> : error ? null : filteredMedicines.length === 0 ? <div className="col-span-full rounded-2xl border border-dashed border-border p-10 text-center text-sm text-muted-foreground">{medicines.length === 0 ? 'No medicines are currently available.' : 'No medicines match this category.'}</div> : filteredMedicines.map((medicine) => <article key={medicine.id} className="rounded-2xl border border-border bg-card p-5">{medicine.imageUrl ? <img src={medicine.imageUrl} alt={medicine.name} className="mb-4 h-40 w-full rounded-xl bg-secondary object-contain" /> : <div className="flex size-12 items-center justify-center rounded-xl bg-secondary text-primary"><Stethoscope size={20} /></div>}<h3 className="mt-2 font-serif text-xl font-extrabold">{medicine.name}</h3>{medicine.category && <p className="mt-1 text-xs text-muted-foreground">{medicine.category}</p>}<div className="mt-5 flex items-center justify-between"><span className="font-semibold">{formatCurrency(medicine.price)}</span><span className="text-xs text-muted-foreground">{medicine.stockQuantity} in stock</span></div><div className="mt-4 flex items-center gap-2"><Button variant="outline" size="sm" disabled={!cart[medicine.id]} onClick={() => setCart({ ...cart, [medicine.id]: Math.max(0, (cart[medicine.id] ?? 0) - 1) })}>−</Button><span className="min-w-6 text-center text-sm">{cart[medicine.id] ?? 0}</span><Button variant="outline" size="sm" disabled={(cart[medicine.id] ?? 0) >= medicine.stockQuantity} onClick={() => setCart({ ...cart, [medicine.id]: (cart[medicine.id] ?? 0) + 1 })}>+</Button><Button className="ml-auto" size="sm" onClick={() => setCart({ ...cart, [medicine.id]: Math.max(1, cart[medicine.id] ?? 0) })}><ShoppingCart size={15} /> Add</Button></div></article>)}</section><aside className="h-fit rounded-2xl border border-border bg-card p-6"><div className="flex items-center gap-3"><ShoppingCart size={18} className="text-primary" /><h3 className="font-serif text-2xl font-extrabold">Your order</h3></div>{cartLines.length === 0 ? <p className="mt-6 text-sm text-muted-foreground">Your cart is empty.</p> : <><div className="mt-6 space-y-3">{cartLines.map(({ medicine, quantity }) => <div key={medicine.id} className="flex justify-between gap-3 text-sm"><span>{medicine.name} × {quantity}</span><span className="font-semibold">{formatCurrency(medicine.price * quantity)}</span></div>)}</div><div className="mt-6 border-t border-border pt-4"><div className="flex justify-between font-semibold"><span>Total</span><span>{formatCurrency(total)}</span></div><label className="mt-5 block text-xs font-semibold text-muted-foreground">Payment method<select value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)} className="mt-2 h-10 w-full rounded-md border border-input bg-background px-3 text-sm font-normal text-foreground"><option value="cash">Cash</option><option value="gcash">GCash record (no online processing)</option></select></label><Button disabled={busy} onClick={() => void checkout()} className="mt-5 w-full">{busy ? 'Placing order…' : 'Place order'} <PackageCheck size={15} /></Button></div></>}</aside></div></div></AppShell>;
}
