-- Rhein-Hilfe Desk: core schema. Every row belongs to one guardian (auth user); RLS enforces it.

create extension if not exists pgcrypto;

-- Profiles ---------------------------------------------------------------------------------
create table if not exists public.profiles (
  id uuid primary key references auth.users on delete cascade,
  full_name text not null default '',
  organization text not null default '',
  created_at timestamptz not null default now()
);

create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, full_name, organization)
  values (new.id, coalesce(new.raw_user_meta_data->>'full_name', ''), coalesce(new.raw_user_meta_data->>'organization', ''))
  on conflict (id) do nothing;
  return new;
end $$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute function public.handle_new_user();

-- Wards (people under guardianship) --------------------------------------------------------
create table if not exists public.wards (
  id uuid primary key default gen_random_uuid(),
  guardian_id uuid not null default auth.uid() references auth.users on delete cascade,
  first_name text not null,
  last_name text not null,
  birth_date date,
  address text,
  residence text,
  phone text,
  health_insurance text,
  court text,
  case_number text,
  guardianship_since date,
  review_due date,
  scope text[] not null default '{}',
  notes text,
  created_at timestamptz not null default now()
);
create index if not exists wards_guardian_idx on public.wards (guardian_id, last_name);

-- Documents (scans, letters, spreadsheets, e-mails) ----------------------------------------
create table if not exists public.documents (
  id uuid primary key default gen_random_uuid(),
  guardian_id uuid not null default auth.uid() references auth.users on delete cascade,
  ward_id uuid references public.wards on delete cascade,
  status text not null default 'processing' check (status in ('processing', 'ready', 'failed')),
  error text,
  source text not null default 'upload' check (source in ('upload', 'example')),
  file_path text,
  file_name text not null,
  mime_type text,
  size_bytes integer,
  title text,
  doc_type text,
  sender text,
  sender_reference text,
  document_date date,
  summary text,
  key_points jsonb not null default '[]',
  amounts jsonb not null default '[]',
  action_required boolean not null default false,
  recommended_action text,
  urgency text check (urgency in ('low', 'medium', 'high')),
  ward_match_reason text,
  full_text text,
  created_at timestamptz not null default now(),
  analyzed_at timestamptz
);
create index if not exists documents_ward_idx on public.documents (ward_id, document_date desc);
create index if not exists documents_guardian_idx on public.documents (guardian_id, created_at desc);

-- Events: deadlines, appointments, hearings, payments, renewals ---------------------------
create table if not exists public.events (
  id uuid primary key default gen_random_uuid(),
  guardian_id uuid not null default auth.uid() references auth.users on delete cascade,
  ward_id uuid not null references public.wards on delete cascade,
  document_id uuid references public.documents on delete set null,
  title text not null,
  description text,
  due_date date not null,
  due_time time,
  kind text not null default 'deadline' check (kind in ('deadline', 'appointment', 'hearing', 'payment', 'renewal', 'other')),
  is_hard_deadline boolean not null default true,
  status text not null default 'open' check (status in ('open', 'done')),
  source text not null default 'ai' check (source in ('ai', 'manual', 'example')),
  created_at timestamptz not null default now()
);
create index if not exists events_due_idx on public.events (guardian_id, status, due_date);
create index if not exists events_ward_idx on public.events (ward_id, due_date);

-- E-mails ----------------------------------------------------------------------------------
create table if not exists public.emails (
  id uuid primary key default gen_random_uuid(),
  guardian_id uuid not null default auth.uid() references auth.users on delete cascade,
  ward_id uuid references public.wards on delete cascade,
  document_id uuid references public.documents on delete set null,
  direction text not null default 'in' check (direction in ('in', 'out')),
  from_address text,
  to_address text,
  subject text,
  body text,
  sent_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists emails_ward_idx on public.emails (ward_id, sent_at desc);

-- Row level security: a guardian only ever sees their own rows -----------------------------
alter table public.profiles enable row level security;
alter table public.wards enable row level security;
alter table public.documents enable row level security;
alter table public.events enable row level security;
alter table public.emails enable row level security;

drop policy if exists "own profile" on public.profiles;
create policy "own profile" on public.profiles for all using (id = auth.uid()) with check (id = auth.uid());

do $$
declare t text;
begin
  foreach t in array array['wards', 'documents', 'events', 'emails'] loop
    execute format('drop policy if exists "own rows" on public.%I', t);
    execute format('create policy "own rows" on public.%I for all using (guardian_id = auth.uid()) with check (guardian_id = auth.uid())', t);
  end loop;
end $$;

-- A ward referenced by a document/event/e-mail must belong to the same guardian.
create or replace function public.check_ward_owner() returns trigger language plpgsql as $$
begin
  if new.ward_id is not null and not exists (select 1 from public.wards w where w.id = new.ward_id and w.guardian_id = new.guardian_id) then
    raise exception 'ward does not belong to this guardian';
  end if;
  return new;
end $$;
drop trigger if exists documents_ward_owner on public.documents;
create trigger documents_ward_owner before insert or update on public.documents for each row execute function public.check_ward_owner();
drop trigger if exists events_ward_owner on public.events;
create trigger events_ward_owner before insert or update on public.events for each row execute function public.check_ward_owner();
drop trigger if exists emails_ward_owner on public.emails;
create trigger emails_ward_owner before insert or update on public.emails for each row execute function public.check_ward_owner();

-- File storage: private bucket, files live under <guardian id>/... -------------------------
insert into storage.buckets (id, name, public, file_size_limit)
values ('documents', 'documents', false, 26214400)
on conflict (id) do nothing;

drop policy if exists "own files read" on storage.objects;
drop policy if exists "own files write" on storage.objects;
drop policy if exists "own files delete" on storage.objects;
create policy "own files read" on storage.objects for select
  using (bucket_id = 'documents' and (storage.foldername(name))[1] = auth.uid()::text);
create policy "own files write" on storage.objects for insert
  with check (bucket_id = 'documents' and (storage.foldername(name))[1] = auth.uid()::text);
create policy "own files delete" on storage.objects for delete
  using (bucket_id = 'documents' and (storage.foldername(name))[1] = auth.uid()::text);
