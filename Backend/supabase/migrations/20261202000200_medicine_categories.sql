begin;

alter table public.medicines
  add column category text check (
    category = btrim(category) and char_length(category) between 1 and 80
  );

notify pgrst, 'reload schema';
commit;
