-- New Supabase projects don't expose tables created over a direct connection to the API roles.
-- Signed-in guardians (role "authenticated") get table access; RLS still limits them to their own rows.
grant usage on schema public to authenticated;
grant select, insert, update, delete on public.profiles, public.wards, public.documents, public.events, public.emails to authenticated;
revoke all on public.profiles, public.wards, public.documents, public.events, public.emails from anon;
revoke all on public._migrations from anon, authenticated;

-- Backfill profiles for accounts created before the grants (trigger runs as definer, but be safe).
insert into public.profiles (id, full_name, organization)
select u.id, coalesce(u.raw_user_meta_data->>'full_name', ''), coalesce(u.raw_user_meta_data->>'organization', '')
from auth.users u
on conflict (id) do update set full_name = excluded.full_name where public.profiles.full_name = '';
