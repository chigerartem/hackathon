-- Work: filled in by hand on the person page (letters rarely say it).
alter table public.wards
  add column if not exists occupation text,  -- e.g. 'Packaging assistant'
  add column if not exists workplace text;   -- e.g. 'Rhein-Werkstätten, Neuss (WfbM)'
