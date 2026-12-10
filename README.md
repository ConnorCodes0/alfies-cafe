# Alfie's Café – QR Table Ordering System

A mobile-first web app that lets customers scan a QR code at their table, browse the menu, manage a basket and pay. Paid orders are sent to the café's POS system, and a protected admin area handles menu management.

## Structure

```
backend/            Python / FastAPI API
  app/api/            routes (presentation-facing)
  app/services/       business layer: table, menu, basket, order, auth
  app/integrations/   payment (Stripe) and POS adapters
  app/data/           data access layer: database session, repositories
  app/models/         SQLAlchemy entities (ERD)
  app/schemas/        request/response validation
  app/core/           configuration, security
  tests/              unit + integration tests
frontend/           TypeScript / React (Vite)
docs/               decision log, AI usage log, test reports
```

## Quick start

Backend (run from `backend/`):

```bash
py -3.12 -m venv .venv                 # Windows. macOS/Linux: python3.12 -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # Windows: copy .env.example .env
uvicorn app.main:app --reload       # http://localhost:8000/docs
pytest
ruff check .
```

Frontend (run from `frontend/`):

```bash
npm install
npm run dev                         # http://localhost:5173
```

PostgreSQL (development and test databases): `docker compose up -d --wait` from the repo root. Start it before the backend or the tests.
