# CLAUDE.md — Alfie's Café Menu & Ordering System

QR-code table ordering web app for a single café: customers browse the menu, manage a basket and pay by card. Paid orders go to the café's existing POS system. A manager-only admin area manages menu items.

- Design spec (requirements, UML, ERD, data dictionary): `docs/stage-one-design-spec.md`
- Implementation report (in progress): `docs/stage-two-implementation-report.md`
- Build plan / progress tracker: `docs/BUILD_PLAN.md`
- Per-phase prompts (readiness check → implement → test): `docs/PHASE_PROMPTS.md`
- **Design diagrams (source of truth):** `docs/diagrams/*.mmd` — class diagram `06`, ERD `10`, checkout/payment/POS sequence `08`. If these differ from the images in the stage one spec, the `.mmd` files win.

Requirement IDs used in code comments, tests and commits: `FR1`–`FR20`, `NFR1`–`NFR12`, `UC-1`–`UC-15` (see the stage one spec).

## Tech stack

| Layer | Choice |
|---|---|
| Frontend (presentation) | TypeScript + React, built with Vite. Mobile-first, responsive |
| Backend (business logic) | Python 3, FastAPI |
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

Layout: `backend/` (`app/api`, `app/services`, `app/data`, `app/models`, `app/integrations`), `frontend/`, and `docker-compose.yml` at the root. Use Python 3.12.

```bash
# Databases (from the repo root; Docker Desktop must be running)
docker compose up -d --wait             # start dev (port 5432) and test (port 5433) Postgres
docker compose down                     # stop

# Backend setup (from backend/, once)
py -3.12 -m venv .venv                 # Windows. macOS/Linux: python3.12 -m venv .venv
.venv\Scripts\Activate.ps1              # PowerShell. macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                    # then set SECRET_KEY

# Backend (from backend/, with the venv active)
alembic upgrade head                    # apply migrations to DATABASE_URL (alembic downgrade base to undo)
python -m app.data.seed                 # sample data; needs SEED_MANAGER_PASSWORD in .env
uvicorn app.main:app --reload           # dev server; health check at /health
pytest                                  # all tests (needs the test database)
pytest -k health                        # tests matching a name, e.g. fr14 once it exists
ruff check .
ruff format .

# Frontend (from frontend/)
npm install
npm run dev                             # Vite dev server
npm run build                           # type-check and production build
npm test                                # Vitest, one run
npm run test:watch                      # Vitest, watch mode
npm run lint

# Diagrams (from the repo root; downloads mermaid-cli on first use)
npx -y @mermaid-js/mermaid-cli -i docs/diagrams/<file>.mmd -o <file>.svg
```

Use a current LTS release of Node.js. An older Node version caused the React/Vite setup errors seen in Step 0.

## Known gaps (don't guess — check BUILD_PLAN.md "Open questions")

UI design isn't done yet and the POS system's API is unknown. Phase 1 settled the `payment_status` values and added an `item_rating` table, but those decisions are marked "(auto-decided by orchestrator, review)" in BUILD_PLAN.md and still need a human to confirm them.
