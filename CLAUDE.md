# Rhein-Hilfe Desk – hackathon project (theme: legal guardianship / Betreuung)

Web app for German legal guardians (Betreuer:innen): each guardian has their own wards; they drag scanned post
(PDF, photos, Excel, Word, .eml) into the app, AI reads it, summarises it, files it under the right person and
turns deadlines into calendar events. UI language: English. Team of two; user speaks Russian.

## Live
- Production: https://hackathon-beige-psi.vercel.app (Vercel project `artem15/hackathon`, root dir `frontend/`)
- Every push to `main` deploys to production. Preview deployments lack Supabase/AI env vars (production only).
- GitHub: https://github.com/chigerartem/hackathon

## Stack (frontend/)
- Next.js 16 (App Router, Cache Components; read `frontend/node_modules/next/dist/docs/` before using Next APIs –
  middleware is `src/proxy.ts`, pages reading cookies use `export const instant = false`, `connection()` in `createClient`).
- Tailwind 4, design tokens in `src/app/globals.css` (warm paper neutrals, brick accent, Newsreader + Instrument Sans).
- Supabase: auth (email+password, accounts created confirmed via admin API in `src/app/actions/auth.ts`),
  Postgres with RLS (every row has `guardian_id = auth.uid()`), private storage bucket `documents/<user id>/...`.
- Schema: `frontend/supabase/migrations/*.sql`, applied automatically on Vercel build (`npm run build` runs
  `scripts/migrate.mjs` first). Add new migrations as new numbered files; new tables need explicit GRANTs to `authenticated`.
- AI: `src/lib/analyze.ts` – Claude (`claude-opus-5-5`) if `ANTHROPIC_API_KEY` is set, else OpenAI (`OPENAI_MODEL`,
  default `gpt-5`). Structured output via Zod schema. Route: `src/app/api/documents/route.ts`.
  Currently OpenAI is used (OPENAI_API_KEY in Vercel production).

## Main screens
`/login`, `/signup`, `/app` (overview + drop zone + example loader), `/app/wards/[id]` (tabs: overview, documents,
dates, e-mails, details), `/app/documents/[id]`, `/app/deadlines`, `/app/inbox` (unassigned post), `/app/wards/new`.

## Data
- `data/` – synthetic dataset of a fictional Betreuungsverein (generator in `data/generator/`, output in `data/output/`).
- `frontend/src/data/example-caseload.json` – 15 example wards for the "Load an example caseload" button,
  built by `frontend/scripts/export_example.py` (run with `~/.local/bin/python3`).

## Rules
- Secrets only in Vercel env / `.env.local` (ignored). Never commit keys. Claude must not type API keys into configs.
- Tools live in `~/.local` (node, npm, vercel, uv, python 3.13, go); PATH is set in `~/.zshrc`.
- Next planned work: calendar sync (Google / iCal), Claude key instead of OpenAI.
