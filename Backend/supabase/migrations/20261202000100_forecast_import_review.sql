begin;

alter table public.forecast_imports
  add column review_status text not null default 'pending'
    check (review_status in ('pending', 'approved', 'test_only')),
  add column reviewed_by uuid references auth.users(id) on delete set null,
  add column reviewed_at timestamptz;

create index forecast_imports_approved_idx
  on public.forecast_imports (created_at, id)
  where review_status in ('approved', 'test_only');

notify pgrst, 'reload schema';
commit;
