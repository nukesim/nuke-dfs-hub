-- Run once in your Supabase project's SQL Editor.
-- Only authenticated owners can read/insert/update their own PGA state.
create table if not exists public.nuke_pga_state (
  user_id uuid primary key references auth.users(id) on delete cascade,
  revision bigint not null default 1 check (revision >= 1),
  state jsonb not null check (jsonb_typeof(state) = 'object' and octet_length(state::text) <= 5000000),
  updated_at timestamptz not null default now()
);
alter table public.nuke_pga_state enable row level security;
revoke all on public.nuke_pga_state from anon, authenticated;
grant select, insert, update on public.nuke_pga_state to authenticated;
drop policy if exists nuke_pga_read_own on public.nuke_pga_state;
create policy nuke_pga_read_own on public.nuke_pga_state for select to authenticated using ((select auth.uid()) = user_id);
drop policy if exists nuke_pga_insert_own on public.nuke_pga_state;
create policy nuke_pga_insert_own on public.nuke_pga_state for insert to authenticated with check ((select auth.uid()) = user_id);
drop policy if exists nuke_pga_update_own on public.nuke_pga_state;
create policy nuke_pga_update_own on public.nuke_pga_state for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
-- No anonymous access, no delete grant. Revision-filtered PATCH prevents lost updates.
