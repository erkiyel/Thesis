-- Speed up the bulk order, payment, item, and tracking reads used by the PHP API.
begin;

create index if not exists orders_created_at_idx
  on public.orders (created_at desc);

create index if not exists orders_client_created_at_idx
  on public.orders (client_id, created_at desc);

create index if not exists order_items_order_id_idx
  on public.order_items (order_id);

create index if not exists payments_order_created_id_idx
  on public.payments (order_id, created_at desc, id desc);

create index if not exists order_tracking_events_order_event_id_idx
  on public.order_tracking_events (order_id, event_time desc, id desc);

commit;
