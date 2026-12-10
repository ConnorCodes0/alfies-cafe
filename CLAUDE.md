# CLAUDE.md — Alfie's Café Menu & Ordering System

QR-code table ordering web app for a single café: customers browse the menu, manage a basket and pay by card. Paid orders go to the café's existing POS system. A manager-only admin area manages menu items.

- **Requirements for building: `docs/REQUIREMENTS.md`** (every FR, NFR, UC, client answer and the data dictionary, condensed). The full design spec `docs/stage-one-design-spec.md` is the submitted report, about 4× larger: don't read it in full.
- Implementation report (in progress): `docs/stage-two-implementation-report.md`
- Build plan / progress tracker: `docs/BUILD_PLAN.md`
- Per-phase prompts (readiness check → implement → test): `docs/PHASE_PROMPTS.md`
- Automated phase runner (branches, fresh sessions, logs, alerts): `scripts/run_phases.py`, see `docs/RUNNING_PHASES.md`. When run by it, don't run git commands that change the repo; the script commits.
- **Design diagrams (source of truth):** `docs/diagrams/*.mmd` — class diagram `06`, ERD `10`, checkout/payment/POS sequence `08`. If these differ from the images in the stage one spec, the `.mmd` files win.

Requirement IDs used in code comments, tests and commits: `FR1`–`FR20`, `NFR1`–`NFR12`, `UC-1`–`UC-15` (see `docs/REQUIREMENTS.md`).

## Tech stack

| Layer | Choice |
|---|---|
| Frontend (presentation) | TypeScript + React, built with Vite. Mobile-first, responsive |
| Backend (business logic) | Python 3, web framework **TBD** (FastAPI assumed below — update if different) |
| Database (data) | PostgreSQL, run locally in Docker |
| Payments | Stripe (official Python library), test mode only during development |
| Tests | pytest (backend), Vitest + React Testing Library (frontend, assumed) |
| Version control | GitHub |

Architecture is a 3-layer client–server design. Keep these layers separate:
`frontend/` → HTTP API → service modules (table/session, menu, basket and checkout, orders, auth) → data access → Postgres.

## Coding conventions

- **Money:** always `decimal.Decimal` in Python and `NUMERIC(10,2)` in SQL. Never use floats for prices, subtotals or totals. On the frontend, display values the API calculates. Do not recalculate totals client-side as the source of truth.
- **Business rules live in the service layer.** Route handlers and React components stay thin. The rules are: unavailable items can't be added to the basket (FR6), totals recalculate on every change (FR13), an empty basket can't check out (FR14), orders go to the POS only after payment succeeds (FR20), and deletes need confirmation (FR19).
- **Order items snapshot `unit_price`** at the time of ordering. Never read the current menu price for an old order.
- **Payments:** never store or log raw card data (NFR8). Use the provider's hosted fields/checkout. Store only the amount, status and provider reference.
- **Admin auth:** passwords are stored only as hashes (bcrypt/argon2). Every admin route checks authorisation (NFR7).
- **Personal data** (name, email, optional phone) is limited to what checkout needs (UK GDPR, NFR12). Don't log it.
- **Follow the diagrams.** Class and method names come from `docs/diagrams/06-class-diagram.mmd` (in snake_case for Python), and tables and columns from `10-entity-relationship-diagram.mmd`. If the design changes, update the `.mmd` file in the same commit.
- **Payment/POS failure paths** (`diagrams/08`): if a payment's status is unknown, check it with the provider and never charge again automatically. If the POS doesn't confirm, keep the paid order and mark POS delivery as pending.
- **External systems** (payment, POS, email) sit behind small interface classes (`PaymentService`, `POSService`) so they can be faked in tests.
- Python: type hints everywhere, `snake_case`, formatted with `ruff format` and linted with `ruff check`.
- TypeScript: `strict` mode, functional components and hooks, `PascalCase` components, `camelCase` everything else.
- Secrets go in `.env` (git-ignored). Keep `.env.example` up to date.
- Every new feature gets a test that names the requirement it covers, e.g. `test_fr14_empty_basket_cannot_checkout`.

## Commands

> Assumed layout: `backend/`, `frontend/`, `docker-compose.yml` at the root. Fix these to match the repo once confirmed.

```bash
# Database
docker compose up -d db                 # start Postgres
docker compose down                     # stop

# Backend (from backend/)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload           # dev server
pytest                                  # all tests
pytest -k fr14                          # tests for one requirement
ruff check . && ruff format .

# Frontend (from frontend/)
npm install
npm run dev                             # Vite dev server
npm run build                           # production build
npm test                                # Vitest
npm run lint

# Phase runner
python scripts/run_phases.py --dry-run            # show plan
python scripts/run_phases.py                      # run phases 1-9
python scripts/run_phases.py --resume             # continue after a stop

# Diagrams
mmdc -i docs/diagrams/<file>.mmd -o /tmp/<file>.svg   # render/validate a diagram
```

Use a current LTS release of Node.js. An older Node version caused the React/Vite setup errors seen in Step 0.

## Working efficiently

- Don't guess at gaps: decisions live in the Open questions table in `docs/BUILD_PLAN.md`.
- Read only what the task needs: the relevant `BUILD_PLAN.md` phase, the relevant `REQUIREMENTS.md` rows and the relevant `.mmd` diagram. Use Grep/Glob to find code before opening files, and read line ranges of big files.
- Don't open images, `build-logs/*.jsonl` or the full design spec.
- Keep output small: `pytest -q --tb=short`, `--lf` to re-run failures, and `| tail -n 40` for long logs.
- Simple commands: one per call, relative paths from the repo root, no `VAR=x cmd` prefixes (use `.env`), no `cd` combined with git.
