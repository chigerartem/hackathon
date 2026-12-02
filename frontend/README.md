# Rhein-Hilfe Desk (frontend)

Next.js 16 + TypeScript + Tailwind 4. Deployed on Vercel (project `hackathon`, root directory `frontend/`).

## Run locally

```bash
cp .env.example .env.local   # then set SESSION_SECRET (openssl rand -base64 32)
npm install
npm run dev
```

## What exists

- `/login`: sign in with a staff email and the shared demo password (`DEMO_PASSWORD` in `.env.example`), or one-click demo accounts.
- `/welcome`: three-step onboarding (confirm details, caseload snapshot, deputy and digest preferences).
- `/app`: placeholder desk after onboarding.

Sessions are signed JWT cookies (`jose`); onboarding answers live in a second signed cookie until there is a backend.

Demo staff and their caseload come from the synthetic dataset:

```bash
python3 scripts/export_demo_data.py   # writes src/data/demo.json from data/output/structured/rhein_hilfe.sqlite
```
