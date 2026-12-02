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
- Tailwind 4, design tokens in `src/app/globals.css`: **modelled on the Claude desktop app** (warm dark greys, sidebar `bg-side`,
  system sans, serif for headings/greeting, clay only for the brand mark). Colour only as status: red = overdue, amber = due ≤14 days,
  green = done. Minimal, only what's needed.
- Per-person relationship graph only (live d3-force + SVG, Obsidian-style: draggable, hover highlight; `src/components/graph.tsx`,
  data `wardGraph` in `src/lib/graph.ts` incl. family/professional contacts). No caseload-wide graph – the user does not want it.
- Person page = dashboard (`?tab=overview`): personal & contact, what needs doing, guardianship, family & contacts, graph,
  document folders, health, money. Data: ward columns + `profile` jsonb + `contacts` table (migration 0003).
  Personal, guardianship and health cards and contacts are editable by hand (`?edit=…`, forms in
  `src/app/app/wards/[id]/edit-forms.tsx`, actions `updateWard`/`saveContact`/`deleteContact`); work = migration 0004.
- Dates are closed with "Mark done" + 5 s Undo (`src/components/done-button.tsx`), never with a bare checkbox.
- Document folders (Finances, Health & care, Court, …) are derived from `doc_type` via `FOLDERS`/`folderOf` in `src/lib/types.ts`.
- `/` lets visitors choose: working guardian (→ `/start`, private sandbox with example data) or trainee guardian (placeholder,
  to be designed later). Reset via `src/app/reset/route.ts`.
- Supabase: auth (sandbox accounts created confirmed via admin API in `src/app/start/route.ts`),
  Postgres with RLS (every row has `guardian_id = auth.uid()`), private storage bucket `documents/<user id>/...`.
- Schema: `frontend/supabase/migrations/*.sql`, applied automatically on Vercel build (`npm run build` runs
  `scripts/migrate.mjs` first). Add new migrations as new numbered files; new tables need explicit GRANTs to `authenticated`.
- AI: `src/lib/analyze.ts` – Claude (`claude-opus-5-5`) if `ANTHROPIC_API_KEY` is set, else OpenAI (`OPENAI_MODEL`,
  default `gpt-5`). Structured output via Zod schema. Route: `src/app/api/documents/route.ts`.
  Currently OpenAI is used (OPENAI_API_KEY in Vercel production).
- Voice assistant: OpenAI Realtime over WebRTC (`src/components/voice-assistant.tsx`, floating "Ask by voice" in `/app`).
  `/api/voice/session` builds a caseload overview into the instructions and returns an ephemeral client secret
  (model `OPENAI_REALTIME_MODEL`, default `gpt-realtime-2.1`, falls back to `gpt-realtime`); the model calls read-only
  tools (`src/lib/voice.ts`) that the browser runs via `/api/voice/tool` with the guardian's RLS session.
  Turn-taking is done in the browser (server_vad with create/interrupt_response off): sounds < 0.3 s are dropped,
  and only ≥ 0.7 s of speech interrupts the assistant. Instructions demand a native accent per language.

## Main screens
`/` (choose guardian type), `/start` (sandbox), `/app` (greeting, central upload box with voice "Ask", status tiles, overdue /
next 2 weeks / recently filed), `/app/wards/[id]` (status tiles + what needs doing; tabs: folders, connections graph, dates,
e-mails, details), `/app/documents/[id]`, `/app/deadlines`, `/app/inbox` (unassigned post), `/app/wards/new`.

## Data
- `data/` – synthetic dataset of a fictional Betreuungsverein (generator in `data/generator/`, output in `data/output/`).
- `frontend/src/data/example-caseload.json` – 15 example wards for the "Load an example caseload" button,
  built by `frontend/scripts/export_example.py` (run with `~/.local/bin/python3`).

## Rules
- Secrets only in Vercel env / `.env.local` (ignored). Never commit keys. Claude must not type API keys into configs.
- Tools live in `~/.local` (node, npm, vercel, uv, python 3.13, go); PATH is set in `~/.zshrc`.
- Next planned work: calendar sync (Google / iCal), Claude key instead of OpenAI.
