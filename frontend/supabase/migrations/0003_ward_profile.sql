-- Richer person file: personal details, health and money overview, and contacts (relatives, doctors, caseworkers).

alter table public.wards
  add column if not exists gender text,
  add column if not exists marital_status text,
  add column if not exists nationality text,
  add column if not exists languages text[] not null default '{}',
  add column if not exists religion text,
  add column if not exists place_of_birth text,
  add column if not exists email text,
  add column if not exists care_level smallint,          -- Pflegegrad 0-5
  add column if not exists disability_degree smallint,   -- GdB
  add column if not exists aids text[] not null default '{}',
  add column if not exists id_card_valid_until date,
  add column if not exists communication_notes text,
  add column if not exists wishes text,
  -- { diagnoses: [], medications: [], benefits: [], debts: [], accounts: [] } – read-only overview data
  add column if not exists profile jsonb not null default '{}';

create table if not exists public.contacts (
  id uuid primary key default gen_random_uuid(),
  guardian_id uuid not null default auth.uid() references auth.users on delete cascade,
  ward_id uuid not null references public.wards on delete cascade,
  role text not null,          -- 'Relative', 'GP', 'Landlord', 'Benefits caseworker', ...
  name text not null,
  relation text,               -- for relatives: 'Sister', 'Son', ...
  phone text,
  email text,
  emergency boolean not null default false,
  notes text,
  created_at timestamptz not null default now()
);
create index if not exists contacts_ward_idx on public.contacts (ward_id);

alter table public.contacts enable row level security;
drop policy if exists "own rows" on public.contacts;
create policy "own rows" on public.contacts for all using (guardian_id = auth.uid()) with check (guardian_id = auth.uid());

drop trigger if exists contacts_ward_owner on public.contacts;
create trigger contacts_ward_owner before insert or update on public.contacts for each row execute function public.check_ward_owner();

grant select, insert, update, delete on public.contacts to authenticated;
revoke all on public.contacts from anon;
