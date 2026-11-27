-- Habits cloud sync: run once in Supabase → SQL Editor → New query → Run.
-- One row per user holding the whole app state as JSON (last write wins).

create table if not exists public.habit_data (
  user_id    uuid primary key default auth.uid() references auth.users on delete cascade,
  data       jsonb       not null,
  updated_at timestamptz not null default now()
);

-- Row-level security: every user can only read and write their own row.
alter table public.habit_data enable row level security;

drop policy if exists "own row" on public.habit_data;
create policy "own row" on public.habit_data
  for all to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);
