-- Keep old Excel sales reports out of the active forecast while preserving an
-- auditable copy for five years. Reports older than fifteen years are purged
-- by the manager/admin retention endpoint.
begin;

alter table public.forecast_imports
  add column if not exists sales_start_date date,
  add column if not exists sales_end_date date,
  add column if not exists archived_at timestamptz;

create index if not exists forecast_imports_active_sales_end_idx
  on public.forecast_imports (sales_end_date, created_at)
  where archived_at is null;

create table if not exists public.forecast_import_archives (
  id uuid primary key default gen_random_uuid(),
  original_import_id uuid not null unique,
  uploaded_by uuid not null references public.profiles(id) on delete restrict,
  file_name text not null check (char_length(file_name) between 1 and 255),
  source_columns jsonb not null default '{}'::jsonb,
  source_records jsonb not null default '[]'::jsonb,
  forecast_records jsonb not null default '[]'::jsonb,
  transaction_records jsonb not null default '[]'::jsonb,
  monthly_revenue_records jsonb not null default '[]'::jsonb,
  source_sha256 text,
  review_status text not null default 'pending'
    check (review_status in ('pending', 'approved', 'test_only')),
  reviewed_by uuid references auth.users(id) on delete set null,
  reviewed_at timestamptz,
  raw_row_count integer not null default 0 check (raw_row_count >= 0),
  valid_row_count integer not null default 0 check (valid_row_count >= 0),
  invalid_row_count integer not null default 0 check (invalid_row_count >= 0),
  duplicate_row_count integer not null default 0 check (duplicate_row_count >= 0),
  created_at timestamptz not null default now(),
  sales_start_date date,
  sales_end_date date,
  archived_at timestamptz not null default now()
);

alter table public.forecast_import_archives enable row level security;
grant select, insert, delete on table public.forecast_import_archives to service_role;

create index if not exists forecast_import_archives_sales_end_idx
  on public.forecast_import_archives (sales_end_date, archived_at);

notify pgrst, 'reload schema';
commit;
