# Build Plan — Alfie's Café Menu & Ordering System

Phased plan derived from `stage-one-design-spec.md` (design), `stage-two-implementation-report.md` (implementation so far) and the Mermaid diagrams in `diagrams/`. Where they differ, the Mermaid diagrams win.
Edit freely: tick boxes as you go, re-order tasks, add notes under each phase.

**Status key:** `[ ]` to do · `[x]` done · `[~]` in progress · `[-]` dropped

The backend is built first (phases 1–5) because the UI design section of the spec isn't finished yet. Phase 6 unblocks the frontend.

---

## Phase 0 — Environment setup ✅

- [x] GitHub repo created and cloned in VS Code
- [x] React (Vite) frontend scaffolded and running
- [x] Postgres running in Docker, DB connection working
- [x] Node.js upgraded to fix the React/Vite install error
- [ ] Choose the Python web framework (FastAPI / Flask / Django) and scaffold `backend/`
- [ ] Add `.env.example`, `.gitignore`, ruff and pytest config
- [ ] Confirm the commands in `CLAUDE.md` match the repo
- [ ] Lay out `backend/` packages to match the architecture diagram (`diagrams/05`): `api/` (presentation), `services/` (qr_table, menu, basket_checkout, orders, auth), `data/` (data access)
- [x] Mermaid design sources added to `docs/diagrams/`

**Done when:** `docker compose up`, the backend dev server and `npm run dev` all start cleanly, and an empty `pytest` run passes.

---

## Phase 1 — Data layer ✅

Covers: Data dictionary (Table 9), ERD (`diagrams/10`), class diagram (`diagrams/06`).

- [x] Set up the migrations tool (e.g. Alembic)
- [x] Create tables: `menu`, `menu_item`, `cafe_table`, `customer_session`, `basket`, `basket_item`, `customer_order`, `order_item`, `manager`, `payment`
- [x] Add constraints from the data dictionary (price ≥ 0, quantity > 0, rating 1–5, unique `qr_reference`, unique basket per session)
- [x] Decide `category` values (see Open question 1) and enforce them with a CHECK constraint or enum
- [x] Define `payment_status` / `payment.status` values (Open question 3). The diagrams imply at least `pending`, `approved`, `declined` and `unresolved`
- [x] One order → many `payment` rows (ERD `||--o{`), so a declined payment followed by a retry keeps both records
- [x] Add a POS delivery status to `customer_order` (e.g. `pos_status`: `pending` / `sent` / `confirmed` / `failed`). `diagrams/03` and `08` need it, but it's not in the ERD yet (Open question 10)
- [x] Resolve the `MANAGER ||--o{ MENU` relationship, which has no FK column (Open question 11)
- [x] Add a ratings table if ratings stay in scope (Open question 4)
- [x] Seed script: one menu, sample items in each category (some unavailable), ~10 tables with QR references, one manager account
- [x] Data-access layer (repositories) with tests against a test database

**Phase 1 notes (implement step):**
- Migration: `backend/migrations/versions/0001_initial_schema.py` (`alembic upgrade head` / `alembic downgrade base` from `backend/`). Tests migrate the test DB with Alembic and check the migration matches the ORM models.
- ORM models stay in `backend/app/models/` (the layout in `CLAUDE.md`); repositories are in `backend/app/data/repositories/`. Repositories flush but never commit; services own the transaction.
- Seed: `python -m app.data.seed` from `backend/` needs `SEED_MANAGER_PASSWORD` in `backend/.env` (see `.env.example`). 15 items across the 6 categories (3 unavailable), tables `alfies-table-01`…`10`, one manager (Argon2 hash). Safe to re-run.
- The dev database is migrated to `0001`, but the seed has **not** been run against it yet, because no `SEED_MANAGER_PASSWORD` is set in `.env`. Set one and run the seed.
- Dropped from the earlier draft models: `customer_session.last_active_at` and the `customer_order.status` lifecycle column (replaced by `pos_status`). Session expiry can add `last_active_at` in a Phase 2 migration if needed.
- Manager lockout columns (`failed_login_count`, `locked_until`) wait for a Phase 3 migration.

**Phase 1 notes (test step, 2026-12-04):** 101 pytest tests pass against the test database (port 5433), and `ruff check` and `ruff format --check` are clean. The tests prove the migration goes up → down → up and matches the models, the DB rejects bad data for every constraint, and every table supports create/read. They also show Decimal money doesn't drift (2.10 + 0.20 == 2.30) and the seed (both the function and the `main()` command) can run twice with exact counts: 1 menu, 15 items, 3 unavailable, 6 categories, 10 tables, 1 manager. Diagram 10 renders with mermaid-cli. New checks are in `backend/tests/integration/test_phase1_verification.py`. The dev database still isn't seeded (it needs `SEED_MANAGER_PASSWORD`).

**Done when:** migrations run up and down cleanly, the seed loads, and repository tests pass.

---

## Phase 2 — Customer core: table, menu, basket ✅

Covers: FR1–FR8, FR10–FR13 · UC-1 to UC-8 · `diagrams/07` (QR + basket) and the top half of `diagrams/03`.

- [x] `POST /api/sessions {qr_reference}` → validates the reference, creates a `CustomerSession` and returns the table; the session ID is set as an HttpOnly cookie, not returned in the body (FR1, FR2). (Was `GET /t/{qr_reference}` returning the session ID; changed in the Phase 2 readiness check — auto-decided by orchestrator, review)
- [x] Invalid/unknown QR reference → 404 `invalid_qr` message, no session created (`diagrams/03`, `07`)
- [x] `GET /api/menu` → items grouped by category, including availability (FR3)
- [x] `GET /api/menu/items/{id}` → name, image, description, price, average rating (FR4, FR5)
- [x] Search by name/keyword and filter by category (FR7). An empty result returns a friendly message (FR8)
- [x] Basket: add item, remove item, update quantity (FR10, FR11)
- [x] Reject adding unavailable items (FR6)
- [x] Basket response shows name, unit price, quantity and subtotal per line, plus the total (FR12, FR13). Calculated server-side with `Decimal`
- [x] Basket persists per session so a lost connection doesn't lose progress (client Q14, NFR9)
- [x] (Could) popular/recommended items (FR9): `GET /api/menu/popular`, by average rating only until paid orders exist (Phase 4)

**Phase 2 notes (implement step, 2026-12-04):**
- API contract: `build-logs/phase-02/01-readiness.md` section 2 (Open question 15). Routes are in `app/api/{sessions,menu,basket}.py`, schemas in `app/schemas/`, shared dependencies (`get_current_session`, cookie name `alfies_session`) in `app/api/deps.py`.
- Services follow `diagrams/06`/`07`: `TableService.validate_reference` and `CustomerSessionService.start_session`/`get_session` (`app/services/qr_table.py`), `MenuService.get_items`/`search_items`/`get_item_details`/`get_popular_items` (`app/services/menu.py`), `BasketService.add_item`/`update_quantity`/`remove_item`/`get_basket`/`recalculate` (`app/services/basket_checkout.py`). Domain errors are in `app/services/errors.py`; `app/api/errors.py` maps them to HTTP and gives every error (including request validation) the body `{"detail": {"code", "message"}}`.
- `BasketRepository.get_for_session(..., for_update=True)` locks the basket row for each basket change (NFR2); `BasketRepository.add` and `MenuRepository.list_popular` were added. No migration.
- 70 new tests in `tests/integration/test_phase2_{sessions,menu,basket}.py` (171 in total pass). The `api` fixture in `tests/conftest.py` runs API requests on the rolled-back test session.
- Not tested yet: two truly concurrent requests on one basket (needs committed data on two connections) — Phase 9 load test.

**Phase 2 notes (test step, 2026-12-04):** 181 pytest tests pass against the test database, and `ruff check` and `ruff format --check` are clean. The test step added `tests/integration/test_phase2_verification.py` (10 tests) for gaps the implement tests didn't pin down: every one of the 6 categories is listed (FR3); a rejected unavailable item leaves a non-empty basket byte-for-byte unchanged (FR6); a full add → merge → add → update → 0/negative rejected → remove walk-through with Decimal totals checked against the lines and the stored `basket.total` after every step (FR10–FR13); reconnecting returns an identical basket (NFR9/Q14); and session B can't read, change or remove session A's basket lines, at both API and service level. Every `diagrams/07` message and branch has a backend test; only the UI "display …" steps aren't covered, because the customer frontend is Phase 6/7.

**Done when:** every listed FR has at least one passing pytest named after it.

---

## Phase 3 — Admin authentication & menu management ✅

Covers: FR18, FR19 · NFR7 · UC-11 to UC-14 · `diagrams/04` and `09`.

- [x] Manager login with hashed credentials, plus session/token handling
- [x] Auth guard on every admin route, with tests showing unauthenticated requests are rejected
- [x] Two checks, as in `diagrams/09`: authenticate at login, then check permission for each action (a logged-in manager without permission gets 403)
- [x] Add menu item (with image upload or URL) — URL in Phase 3; photo upload added later (Open question 26)
- [x] Update menu item, including price
- [x] Disable/enable item without deleting it (client Q11)
- [x] Delete item, with a confirmation step required (FR19)
- [x] Decide what happens to past orders that reference a deleted item. The diagrams say "permanently remove", but `order_item.item_id` is a FK, so a hard delete breaks order history (Open question 12)
- [x] Update an existing item/price. This is a manager need, but it's missing from `diagrams/02`, `04` and `09` (Open question 13) — added to `04`, `06`, `09`; `02` (use cases) not changed
- [x] Basic login rate limiting / lockout

**Phase 3 notes (implement step, 2026-12-05):**
- API contract and auth design: Open question 16. Routes in `app/api/admin.py` (all under `/api/admin`); the admin dependencies (`get_current_manager`, `require_permission(action)`, `require_json_write`, `get_permission_policy`, cookie `alfies_admin`) are in `app/api/deps.py`; no auth logic is in the routes.
- `AuthService` (`app/services/auth.py`): `login`, `get_manager_for_token`, `logout`, `authorise`, `issue_delete_confirmation`/`verify_delete_confirmation`, plus `LoginRateLimiter`. `MenuManagementService` (`app/services/menu.py`): `list_items`, `add_item`, `update_item`, `set_availability`, `remove_item` (validation of price/category/required fields lives here). `Manager.is_authorised(action, policy)`; new `AdminAction` enum.
- Migration `0002_admin_session` (new `AdminSession` model, `AdminSessionRepository`); `BasketRepository.list_containing_item` and `MenuRepository.update_item` added. Dev DB upgraded to `0002`.
- Diagrams `04`, `06`, `09`, `10` updated and render with mermaid-cli.
- 77 new tests in `tests/integration/test_phase3_admin.py` (258 in total pass).
- The login rate limiter is in-process (resets on restart, not shared between workers): revisit in Phase 9.

**Phase 3 notes (test step, 2026-12-05):** 263 backend tests pass (82 in `test_phase3_admin.py`); ruff clean; frontend 1/1. The NFR7 401 loop now finds admin routes from the app's router (plus an OpenAPI cross-check) rather than a hand-written list. FastAPI 0.165 wraps included routers in `_IncludedRouter`, so the walk goes through `original_router`. New tests: a guard that every admin route has a 403 test, a role-based 403 (`manager` vs `admin`), and an old order still loading after its item is soft-deleted. Every branch of diagrams 04 and 09 has a test.

**Done when:** a manager can do full menu CRUD + disable, and all admin endpoints return 401/403 without valid auth.

---

## Phase 4 — Checkout & payment

Covers: FR14–FR17 · NFR8, NFR9 · UC-9, UC-10 · `diagrams/08` (checkout/payment/POS) and the bottom half of `diagrams/03`.

- [x] Checkout summary endpoint: items, quantities, prices, final total (FR15)
- [x] Block checkout on an empty basket (FR14)
- [x] Customer details: name and email required, phone optional (client Q1)
- [x] Notes field for allergens/dietary requests (FR16)
- [x] Before payment, check again that the basket isn't empty and every item is still available. If not, explain why and return the customer to the basket (`diagrams/03`)
- [x] `Order.createOrder(basket)`: create the order and its order items from the basket, snapshotting unit prices
- [x] Stripe integration in test mode via hosted checkout (Stripe Checkout Session); no card data touches our server (FR17, NFR8)
- [x] Payment webhook → update `payment` and order status. Handle duplicate webhooks idempotently
- [x] Payment declined → user sees an error, basket is kept, and they can retry (new `payment` row)
- [x] Payment status unknown/timeout → check the status with the provider. If it's approved, carry on as paid. If it's still unknown, mark it `unresolved` for reconciliation and **don't charge again automatically** (`diagrams/08`)
- [x] Use idempotency keys on provider calls so retries can't double-charge
- [x] Confirmation screen showing the order number and total (client Q9) — API done (`GET /api/orders/{id}`); screen `/order/:id` built in Phase 7
- [x] "Payment succeeded, POS processing pending" screen for when the POS doesn't confirm (`diagrams/08`) — API state done (`payment_status=paid`, `pos_status=pending`); screen built in Phase 7 (`OrderPage`)
- [x] Decide on PayPal / Apple Pay / Google Pay (Open question 2)

**Phase 4 notes (implement step, 2026-12-05):**
- Stripe approach and states: Open question 17; state diagram `diagrams/11-order-payment-states.mmd`; `diagrams/06` gains `OrderService`, `PaymentGateway` and the new `PaymentService` methods. No migration: `payment.provider_reference` holds the Checkout Session ID.
- Routes: `GET /api/checkout/summary` (`app/api/checkout.py`), `POST /api/orders`, `POST /api/orders/{id}/payments` (retry), `GET /api/orders/{id}` (`app/api/orders.py`), `POST /api/payments/webhook` (`app/api/payments.py`). New errors: 409 `basket_empty`/`basket_invalid` (with `problems`)/`order_already_paid` (with `order_id`)/`payment_in_progress`/`payment_unresolved`, 422 `invalid_customer_details` (with `fields`, never values), 404 `order_not_found`, 503 `payment_unavailable`, 400 `invalid_signature`. `DomainError.extra()` adds those fields to the error body.
- Services: `CheckoutService` (`get_summary`, `lock_and_check`) in `app/services/basket_checkout.py`; `OrderService` (`create_order` = `Order.createOrder(basket)`, `retry_payment`, `get_order`) and `PaymentService` (`process_payment`, `handle_payment_result`, `verify_payment`, `settle_open_attempt`, `reconcile_unresolved`) in `app/services/orders.py`. Provider adapters in `app/integrations/payment/` (`base`, `stripe_gateway`, `fake`); POS hook `POSService.submit_paid_order` with a no-op `DeferredPOSService` in `app/integrations/pos/` (Phase 5 replaces it via `get_pos_service`).
- Locks are always basket → payment, so the webhook and customer requests can't deadlock. Gateway call failures roll back a savepoint: nothing is created and nothing can have been charged.
- Settings: `PUBLIC_APP_URL`, `CHECKOUT_SESSION_MINUTES` (31: Stripe's minimum is 30); `sk_live_`/`rk_live_`/`pk_live_` keys are refused unless `ENVIRONMENT=production`.
- 49 new tests in `tests/integration/test_phase4_{checkout,payments}.py` (fixtures in `tests/integration/conftest.py`); 311 pass, 1 skipped (the live Stripe test-mode test needs an `sk_test_` key). Not yet done: a real test-mode payment and `stripe listen` webhooks (no test keys or Stripe CLI on this machine), and `reconcile_unresolved` has no scheduler yet (Phase 5 reconciliation job).

**Phase 4 notes (test step, 2026-12-05):** 3 tests added for diagram 11 branches that had none (unknown → verify called; Verifying → Declined; Unresolved → Declined by reconciliation). 314 pass, 1 skipped. NFR8 grep of code and logs found no card numbers. **Phase 4 not ticked:** the Stripe test-mode end-to-end payment (card 4242…) has not run, because `backend/.env` has no `sk_test_` key and the Stripe CLI isn't installed. To finish: add the test keys, run `test_fr17_live_stripe_test_mode_checkout_session`, then pay one hosted checkout with 4242 4242 4242 4242 while `stripe listen` forwards to `/api/payments/webhook`.

**Done when:** a test-mode payment creates a paid order, a failed payment leaves the basket intact, and webhook tests pass.

---

## Phase 5 — POS integration & notifications ✅

Covers: FR20 · UC-15 · client Q9, Q12 · `diagrams/08`.

- [ ] Find out the café's POS system and its API (Open question 5) — still unknown; built against the interface + stub
- [x] `POSService` interface + a fake/stub implementation for development and tests
- [x] Send only **paid** orders to the POS, including the table number and notes
- [x] Wait for the POS to acknowledge each order. On error/timeout, keep the paid order, set `pos_status = failed/pending` and flag it for staff (`diagrams/03`, `08`)
- [x] Background retry for undelivered orders, so they aren't lost (NFR9)
- [x] Reconciliation job/report for `unresolved` payments and undelivered POS orders
- [ ] Real POS adapter once the API is known
- [x] Confirmation email with a digital receipt, sent once the POS confirms the order (client Q9, `diagrams/03`, `08`). Pick the email provider (Open question 6) — SMTP behind `EmailService`; production provider in Phase 10

**Progress notes (implement step):** `POSClient` (vendor adapter: `StubPOSClient` chosen by `POS_PROVIDER=stub`/`POS_STUB_MODE`, `FakePOSClient` for tests) and `POSDeliveryService` (`app/services/pos_delivery.py`, the `POSService`). `PaymentService._mark_paid` now only queues the order; `deliver_paid_orders()` sends it to the POS **after** the payment commit. Payload = `order_id` (idempotency key `alfies-order-{id}`), table number/reference, items, quantities, snapshotted unit prices, total, notes, customer name (no email/phone). `sent` + attempt committed before the call; ack → `confirmed` + receipt; outage/timeout → `pending`; rejected or `POS_MAX_ATTEMPTS` reached → `failed`. Retry/reconciliation job `app/jobs/reconcile.py` (APScheduler in the FastAPI lifespan every `POS_RETRY_SECONDS`, or `python -m app.jobs.reconcile`): exponential backoff, `SKIP LOCKED`, stale `sent` retried, then unresolved payments re-checked and failed receipts resent. Receipts: `ReceiptService` + `EmailService` (`console` default, `smtp` + opt-in Mailpit profile in docker-compose). Admin: `GET /api/admin/orders/undelivered`, `POST /api/admin/orders/{id}/pos-retry`, `GET /api/admin/reconciliation` (`orders.view` / `orders.retry`). `GET /api/orders/{id}` now returns `status_message` ("Payment succeeded, POS processing pending."). Tests: `tests/integration/test_phase5_{pos,receipts}.py` (40 tests); full suite 363 passed, 1 skipped.

**Phase 5 notes (test step, 2026-12-05):** 2 tests added for gaps: the retry job run twice with a recovered `StubPOSClient` sends once and sends one receipt; max retries exceeded flags `needs_staff` on the reconciliation report (job and admin API). Every POS/receipt branch of `diagrams/03` and `08` has a test. 365 pass, 1 skipped; ruff clean; frontend 1/1. **Ticked against the stub** ("Done when" allows the stub). The real POS adapter and Open question 5 stay open until the café's POS vendor is known.

**Done when:** a paid order shows up in the POS (or stub) with the table number, and a POS outage doesn't lose the order.

---

## Phase 6 — UI design (blocking the frontend) ✅

The spec's "User Interface Design" section is empty. Finish it before Phase 7.

- [x] Wireframes for: menu (with categories + search), item detail, basket, checkout, confirmation, rating
- [x] Wireframes for admin: login, item list, add/edit form, delete confirmation
- [x] Mobile-first layout plus tablet/desktop breakpoints (NFR6, NFR10)
- [x] Clear "unavailable" styling (client Q5)
- [x] Add the designs to `docs/stage-one-design-spec.md` (or a new `docs/ui-design.md`) — in `docs/ui-design.md`, screen flow in `docs/diagrams/12-screen-flow.mmd`, summary in the spec

**Phase 6 notes (test step, 2026-12-05):** Reviewed `docs/ui-design.md` against REQUIREMENTS. Every customer/admin FR (FR1–FR20) and UC-1–UC-14 maps to at least one screen; UC-15 (view orders in the POS) happens in the café's external POS, so it has no screen in this app by design. All 15 UI states from the readiness check have a design. NFR5, NFR6 and NFR10 pass at design level (to be confirmed in Phase 9). `mmdc` (via `npx @mermaid-js/mermaid-cli`) renders `diagrams/12-screen-flow.mmd` without errors. Backend: 365 passed, 1 skipped; frontend: 1 passed. Endpoint gaps were added as tasks to Phases 7 and 8 below.

---

## Phase 7 — Customer frontend

Covers: NFR3–NFR6, NFR10, NFR11.

- [x] Routing: `/t/:qrRef` → menu → item → basket → checkout → confirmation
- [x] Typed API client (types generated from or matching backend schemas)
- [x] Menu page with category filter, search and empty-state message
- [x] Item detail with a 1–5 star rating display
- [x] Basket with live quantity updates and totals (no page refresh)
- [x] Checkout form + notes, then redirect to Stripe Checkout (`checkout_url` from `POST /api/orders`); confirmation page `/order/:id` reads `GET /api/orders/{id}` (Open question 17)
- [x] Session restored after a reload or lost connection
- [x] Rate items after ordering (if kept in scope)
- [x] Backend (from Phase 6 review): add `POST /api/orders/{id}/ratings {item_id, rating}`, for paid orders only, one rating per order line, owned by the current session (Open question 19). Add `is_rated` to each `OrderOut.items` line so the confirmation page can show "✔ Thanks" and read-only stars (`ui-design.md` §5.7)
- [ ] (Optional) Add `table_number` to `OrderOut`; until then the confirmation header uses the session's table number (Open question 20). Skipped: the header shows the session's table number (Open question 22)
- [x] Component tests for basket and checkout

**Phase 7 notes (implement step, 2026-12-06):** Decisions in Open question 22. Backend (committed by the first implement session): `BasketOut.can_checkout`, `RatingService` + `POST /api/orders/{id}/ratings`, `is_rated` on order lines, `app/export_openapi.py` → `backend/openapi.json` (re-exported, unchanged), tests in `tests/integration/test_phase7_api.py`. Frontend: `src/api/*` (typed client, `ApiError`), `src/state/*` (session, basket, toast providers), `src/components/*` (ui-design §4), `src/layouts/{RootLayout,CustomerLayout}.tsx` (providers, offline toast, session-ended/offline/loading screens, focus moved to `main` on navigation, skip link), `src/pages/{QrLanding,MenuPage,ItemPage,BasketPage,CheckoutPage,OrderPage,NotFound}.tsx`, `src/routes.tsx`, `src/styles/{tokens,app}.css`; the Vite template files were removed. Order page re-checks a `pending` payment every 3 s for up to 60 s. Tests: 68 Vitest tests (`src/**/*.test.ts(x)`, fake `fetch` in `src/test/api.tsx`) covering FR1, FR3–FR17, Q14, diagram 03/08 branches and the type drift check; backend 379 passed, 1 skipped; `ruff`, `eslint` and `tsc -b && vite build` are clean (JS 109 kB gzip). Not done: a manual run against the live backend in a browser and a real Stripe test-mode payment (no test keys, see Phase 4); no privacy notice page exists yet for the checkout link (Phase 10).

---

## Phase 8 — Admin frontend

- [x] Login page
- [x] Menu item table with enable/disable toggles
- [x] Add/edit item form with validation
- [x] Delete with a confirmation dialog
- [x] Logout / session expiry
- [x] Backend (from Phase 6 review): add `categories: [{code, label}]` to `GET /api/admin/menu-items` for the add/edit form's category select; fall back to the 6 fixed codes until then (Open question 20)
- [x] Backend (from Phase 6 review): add `table_number` to `UnresolvedPaymentOut` in `GET /api/admin/reconciliation`, or drop the table from that row in the "Orders needing attention" wireframe (`ui-design.md` §7.5)
- [x] (Optional) "Orders needing attention" page `/admin/orders` using the Phase 5 endpoints (`ui-design.md` §7.5)

---

## Phase 9 — Non-functional testing & hardening

- [x] Load test with 50 concurrent sessions browsing, editing baskets and checking out (NFR1, NFR2), using e.g. Locust or k6 (`tests/nfr/locustfile.py` + `check_integrity.py`; 0 failures, p95 300 ms, 0 integrity violations)
- [x] Menu loads in < 3 s on throttled mobile (NFR3) (Playwright, Slow 4G + 4× CPU: 1.9–2.6 s)
- [x] Add-to-basket < 1 s for 95% of requests (NFR4) (p95 230 ms)
- [x] Cross-browser check: Chrome, Safari, Edge, Firefox (NFR11) (engines automated; real iPhone Safari and real Edge still manual)
- [x] Responsive check: phone, tablet, desktop (NFR10) (360/768/1280 px; header link tap target fixed)
- [ ] Usability check: a first-time user orders without help (NFR5) (manual, needs real people)
- [x] GDPR review: privacy notice, data retention, minimal logging (NFR12) (`/privacy`, `app/jobs/retention.py`, log scan test; wording and period need café sign-off, Open question 24)
- [x] Security pass: admin auth, input validation, secrets, HTTPS (security headers, admin route sweep, prod `SECRET_KEY` guard, pip-audit/npm audit in CI; HTTPS/HSTS switch-on is Phase 10)
- [ ] Remove the unused npm `docker` package from `backend/` (`package.json`/`package-lock.json`, 27 advisories, nothing uses it): deletion was blocked in the automated run

---

## Phase 10 — Deployment & report

- [ ] Choose hosting for the frontend, backend and Postgres
- [ ] Production environment variables + Stripe live keys (only after testing is complete)
- [ ] Generate printable QR codes per table
- [ ] Complete the stage two report sections: AI-Assistance, Critical Evaluation, Testing, Requirements Verification, Reflection, Conclusion, References
- [ ] Requirements verification table: each FR/NFR → test(s) → pass/fail
- [ ] Check `docs/diagrams/` still matches the final code. Re-export the figures for the report from the `.mmd` files

---

## Open questions

Found while reading the design. Resolve these with the client or the team and record the decision here.

| # | Question | Where it came from | Decision |
|---|----------|--------------------|----------|
| 1 | The client listed 6 categories (Breakfast, Lunch, Light bites, Drinks, Cakes & Pastries, Merchandise). The data dictionary has 3 (Food/Drink/Merchandise). Which goes in the DB and the UI? | Client Q3 vs Table 9; stage two notes it as a design choice | Use the client's 6 categories, stored as codes `breakfast`, `lunch`, `light_bites`, `drinks`, `cakes_pastries`, `merchandise` in `VARCHAR(30)` with a CHECK constraint (not a Postgres ENUM, so it's easy to change). The UI maps codes to labels. (auto-decided by orchestrator, review) |
| 2 | The client wants card, PayPal, Apple Pay and Google Pay. FR17 only commits to card. Which are in scope? | Client Q8 vs FR17 | Card, Apple Pay and Google Pay are in scope: Stripe Checkout offers them automatically (no code, no domain verification). PayPal is deferred and untested; it can be switched on in the Stripe dashboard later without a code change. (auto-decided by orchestrator, review) |
| 3 | What are the allowed values for `payment_status` / `payment.status`? Suggested: `pending`, `approved`, `declined`, `unresolved` | Table 9 (TBD), `diagrams/08` | `payment.status`: `pending`, `approved`, `declined`, `unresolved`. `customer_order.payment_status`: `pending`, `paid`, `declined`, `unresolved` (default `pending`, written only by the service layer; `is_paid()` means `paid`). Both are CHECK constraints. `payment` also gets `idempotency_key` (UNIQUE) and `updated_at`, and `provider_reference` is unique when not NULL. (auto-decided by orchestrator, review) |
| 4 | Ratings are a project objective, but there's no ratings table and no FR. How are ratings stored and limited (one per order item?) | Objectives vs Tables 3 and 9 | New `item_rating` table: one rating per `order_item` (UNIQUE `order_item_id`), `rating` SMALLINT with CHECK 1–5, plus `item_id`. `menu_item.average_rating` stays as a cached `NUMERIC(2,1)` the service recalculates. Only paid orders can be rated (service rule, Phase 2/7). (auto-decided by orchestrator, review) |
| 5 | Which POS system does the café use, and does it have an API? | Client Q12, FR20 | **Still unknown — ask the client.** Meanwhile: build against `POSClient.send_order(payload) -> POSAck` (raises `POSUnavailableError` / `POSTimeoutError` / `POSRejectedError`) behind `POSDeliveryService`; in-memory `StubPOSClient` selected by `POS_PROVIDER=stub` (default), `POS_STUB_MODE` = succeed/fail/timeout/reject; `POS_PROVIDER=none` sends nothing. The real adapter must honour the `order_id`-based idempotency key and use `POS_TIMEOUT_SECONDS`. (auto-decided by orchestrator, review) |
| 6 | Which email provider for the receipt email? (Now in `diagrams/03` and `08`, so it's in scope) | Client Q9 | SMTP via `smtplib` behind an `EmailService` interface (no vendor lock-in; Brevo/SendGrid/SES plug in through `SMTP_*` settings). Dev default `EMAIL_PROVIDER=console` (logs the subject only); Mailpit is an opt-in docker-compose profile (`--profile mail`). Sent only after `pos_status=confirmed`, at most once (`receipt_sent_at`); failures retried by the job. Production provider and SPF/DKIM decided in Phase 10. (auto-decided by orchestrator, review) |
| 7 | Can employees amend/cancel orders through the POS only, or does our system need to receive those updates back? | Employee user needs | One-way for now: once the POS confirms an order, the POS is the source of truth for amend/cancel; nothing comes back to our system. Revisit when the POS vendor is known (Open question 5). (auto-decided by orchestrator, review) |
| 8 | Python web framework: FastAPI, Flask or Django? | Stage two (not specified) | |
| 9 | Customer name/email are collected, but `customer_order` has no columns for them. Add them, or store them on the session? The receipt email needs the address | Client Q1 vs Table 9 / `diagrams/10` | Store them on `customer_order`: `customer_name VARCHAR(100) NOT NULL`, `customer_email VARCHAR(254) NOT NULL`, `customer_phone VARCHAR(30) NULL`. Collected only at checkout (NFR12); never logged. `order_item` also snapshots `item_name`. (auto-decided by orchestrator, review) |
| 10 | Where is POS delivery status stored? `diagrams/03` and `08` need a pending/failed state, but the ERD has no column for it | `diagrams/08` vs `diagrams/10` | On `customer_order`: `pos_status` (`pending`/`sent`/`confirmed`/`failed`, default `pending`, CHECK), `pos_reference`, `pos_attempts` (≥ 0), `pos_last_attempt_at`, and `receipt_sent_at` so the receipt is never sent twice. Indexed on `(payment_status, pos_status)` for the retry job. (auto-decided by orchestrator, review) |
| 11 | `MANAGER ||--o{ MENU` "manages": add `manager_id` FK to `menu`, or drop the relationship? (Only one café and one menu) | `diagrams/10` | Drop the relationship: no `manager_id` FK. There's one café and one menu, and `manager.role` (CHECK `manager`/`admin`) handles authorisation. Removed from `diagrams/10` and `06`. Reversible by adding a nullable FK later. (auto-decided by orchestrator, review) |
| 12 | The diagrams say "permanently remove" a menu item, but past `order_item`s reference it. Hard delete (with `ON DELETE` rules) or soft delete (`is_deleted`)? | `diagrams/02`, `04`, `09` vs `diagrams/10` | Soft delete: `menu_item.is_deleted` + `deleted_at` (a CHECK keeps them consistent). Soft-deleted items are hidden from every customer query. `order_item.item_id` is `ON DELETE RESTRICT` (an ordered item can't be hard-deleted); `basket_item.item_id` is `ON DELETE CASCADE`. The admin "delete" soft-deletes and the service removes the item from open baskets (Phase 3). (auto-decided by orchestrator, review) |
| 13 | Updating an existing item/price is a manager need, but no admin diagram includes it. Add an "Edit item" branch? | Manager user needs vs `diagrams/04`, `09` | Yes: full edit, including price, through one partial-update route `PATCH /api/admin/menu-items/{id}` (`MenuManagementService.update_item`; permission `menu.update`). Past orders keep their `order_item.unit_price` snapshot; open baskets pick up the new price on their next read (FR13). Not "delete and re-add" (that would give a new `item_id` and break the link to ratings). Added an "Edit" branch to `diagrams/04` and `09` and `updateItem`/`updateMenuItem` to `06`. (auto-decided by orchestrator, review) |
| 16 | Phase 3 admin auth approach and API contract (the implement prompt had `<approach from readiness check>` placeholders) | Phase 3 readiness report (`build-logs/phase-03/02-readiness.md`) | Used the readiness report as-is. Argon2 (`argon2-cffi`), rehash when parameters are out of date. Server-side `admin_session` table (migration `0002`; stores only the SHA-256 of the token, plus `manager_id`, `created_at`, `last_seen_at`, `expires_at`) and an opaque HttpOnly, SameSite=Strict cookie `alfies_admin` (Path `/api/admin`, Secure outside development). 8 h absolute / 30 min idle (`ADMIN_SESSION_HOURS`, `ADMIN_IDLE_MINUTES`); logout deletes the row. CSRF: every admin write must be `application/json` (415 `json_required`) and an `Origin` header, if sent, must be in `CORS_ORIGINS` (403 `origin_not_allowed`) — `CORS_ORIGINS` is used instead of a separate `FRONTEND_ORIGIN`. Login rate limit: 5 failures / 15 min per username+IP → 429 `too_many_attempts` with `Retry-After`, generic 401 `invalid_credentials`, dummy-hash check for unknown users; in-process only (no `failed_login_count`/`locked_until` columns). Two checks as in `diagrams/09`: `get_current_manager` → 401 `auth_required`, then `AuthService.authorise(manager, action)` against a policy table (`menu.view/add/update/disable/delete`; both `manager` and `admin` allowed today; anything else → 403 `forbidden`). Delete is two-step: `POST …/{id}/delete-request` returns a 5-minute HMAC-signed `confirmation_token` bound to item + manager; `DELETE …/{id}` with `{confirmation_token}` → 428 `confirmation_required` if missing, 409 `confirmation_invalid` if bad/expired/other item/other manager, 204 on success (soft delete, removed from open baskets, totals recalculated). Price validation follows the data dictionary (`price >= 0`, two decimal places, fits NUMERIC(10,2)) rather than the readiness report's "above 0". Images are URL only (`https://`, `http://` or a `/` site path); upload is deferred. (auto-decided by orchestrator, review) |
| 14 | Phase 1 naming and schema details the diagrams don't settle | Phase 1 readiness report (`build-logs/phase-01/02-readiness.md`) | Python class `Table` → `CafeTable` (clashes with SQLAlchemy `Table`); class `Order` maps to table `customer_order`; new `Payment` and `ItemRating` classes; ERD attribute names win over class-diagram names (`qr_reference`, `image_url`, `is_available`). Postgres types: `TIMESTAMPTZ`, `NUMERIC(10,2)` money, `INTEGER GENERATED ALWAYS AS IDENTITY` keys; `session_id` is a server-generated `secrets.token_urlsafe(32)`. UNIQUE `(basket_id, item_id)`. `basket_item.unit_price` is a display cache; only `order_item.unit_price` is the snapshot. `manager.role` CHECK `manager`/`admin`. ORM models in `app/models`, repositories in `app/data/repositories`. Dev QR references are `alfies-table-NN` (real codes in Phase 10). (auto-decided by orchestrator, review) |
| 15 | Phase 2 customer API contract and session handling (the implement prompt asked for an "approved contract") | Phase 2 readiness report (`build-logs/phase-02/01-readiness.md`) | Used the readiness report's contract as-is: every route under `/api`; `POST /api/sessions` (not `GET /t/{ref}`, so link previewers can't create sessions); the session ID lives only in an HttpOnly, SameSite=Lax cookie `alfies_session` (Path `/api`, Secure outside development), never in the body; sessions expire a fixed `SESSION_EXPIRY_MINUTES` (180) after `started_at` (no migration); rescanning the same table reuses the session (200), a different table starts a new one. Money is sent as two-decimal JSON strings. Errors are `{"detail": {"code", "message"}}` (404 `invalid_qr`/`item_not_found`/`item_not_in_basket`, 409 `item_unavailable`, 401 `session_required`/`session_expired`, 422 `invalid_category`/`quantity_out_of_range`/`validation_error`). Basket routes use the menu `item_id`; quantity 1–99, adding an existing item adds to its line (capped at 99), PATCH 0 is rejected (use DELETE). Every basket read or change refreshes `unit_price` from the menu, drops soft-deleted lines and saves the recalculated total; unavailable lines stay, marked `is_available: false`. The menu is public; basket routes need the session. FR9 is implemented (by average rating). `CafeTable.validateReference` / `CustomerSession.startSession` from `diagrams/06` live in `TableService` / `CustomerSessionService` (they need the database), so the diagram is unchanged. Added by the implement step: an unavailable line's quantity can be reduced or removed but not increased (409). (auto-decided by orchestrator, review) |
| 17 | Phase 4 Stripe approach and order/payment states (the implement prompt had a `<Stripe approach>` placeholder and an "approved state diagram") | Phase 4 readiness report (`build-logs/phase-04/01-readiness.md`) | Used the readiness report as-is. **Stripe Checkout Session** (hosted page), not Payment Element: GBP, one line for the server-calculated `order.total` in exact pence, `expires_at` 31 min, success URL `{PUBLIC_APP_URL}/order/{id}?session_id={CHECKOUT_SESSION_ID}`, cancel URL back to the basket; no customer details sent to Stripe (NFR12). One `payment` row per attempt with its own `uuid4` idempotency key sent to Stripe. At most one payable attempt per customer session: before a new order or retry, any `pending` attempt is expired at Stripe; if Stripe says it was already paid → 409 `order_already_paid`, still settling → 409 `payment_in_progress`, unreachable → `unresolved`. Any `unresolved` order blocks new checkouts and retries (409 `payment_unresolved`; never charge again automatically). Webhook: signature checked on the raw body; handles `checkout.session.completed`, `async_payment_succeeded`, `async_payment_failed`, `expired`; payment row locked; status only moves forward (no event table); amount/currency mismatch → `unresolved`. `GET /api/orders/{id}` checks with Stripe when the result isn't known yet; `PaymentService.reconcile_unresolved` re-checks `unresolved` payments. Basket cleared only once paid. Retry after a decline re-checks the order's items are still available. States in `diagrams/11`. (auto-decided by orchestrator, review) |
| 18 | Phase 5 POS delivery, retry and receipt design (the implement prompt had a `<real adapter if the POS API is known>` placeholder) | Phase 5 readiness report (`build-logs/phase-05/01-readiness.md`) | Used the readiness report. No real adapter (API unknown). POS submission moved **after** the payment commit. `pos_status`: `sent` (committed before the call, attempt counted), `confirmed`, `pending` (outage/timeout, retried), `failed` (rejected, or `POS_MAX_ATTEMPTS`=10 reached; staff act). The automatic job retries `pending` and `failed` orders while attempts remain (backoff `POS_BACKOFF_BASE_SECONDS`=30 × 2^(n-1), capped at `POS_BACKOFF_MAX_SECONDS`=1800) and `sent` orders older than `POS_STALE_SENT_SECONDS`=120; rows locked `FOR UPDATE SKIP LOCKED`. APScheduler `BackgroundScheduler` in the FastAPI lifespan (`SCHEDULER_ENABLED`, `POS_RETRY_SECONDS`=60), not Celery/RQ. Admin routes `GET /api/admin/orders/undelivered`, `POST /api/admin/orders/{id}/pos-retry` (ignores backoff/limit; 409 `order_not_paid`), `GET /api/admin/reconciliation`, with new actions `orders.view` / `orders.retry` (both roles). Admin responses omit customer name/email/phone; the POS payload includes the customer name but never email/phone (NFR12). Customer `GET /api/orders/{id}` adds `status_message`. Mailpit is opt-in (compose profile) so `docker compose up` is unchanged. (auto-decided by orchestrator, review) |
| 19 | How do customers rate items? No rating endpoint exists and `OrderOut.items` has no line id or rated flag | Phase 6 readiness report (`build-logs/phase-06/01-readiness.md`) §2 | Read-only stars (half stars) plus the number ("4.5", or "No ratings yet") on cards and item detail. Tap-to-rate "Rate your items" section on the confirmation page, paid orders only, one rating per line, then read-only. Phase 7 adds `POST /api/orders/{id}/ratings` `{item_id, rating}` and `is_rated` on each order line; the section stays hidden until then. See `docs/ui-design.md` §5.7. (auto-decided by orchestrator, review) |
| 20 | Phase 6 UI decisions: disabled items (Q5 vs Q11), categories, admin category list, table number on confirmation | Phase 6 readiness report §2, §4 | Disabled items stay **visible** with a text "Unavailable" badge + icon, greyed image and no Add button (Q5, `diagrams/04`); Q11's "hidden" is read as "can't be ordered". Soft-deleted items stay hidden. Customer menu: "All" + the 6 categories as scrolling chips, empty categories hidden. Admin form: Phase 8 adds `categories: [{code,label}]` to `GET /api/admin/menu-items`, falling back to the fixed 6 codes. `table_number` on `OrderOut` is optional; the confirmation falls back to the session's table number. (auto-decided by orchestrator, review) |
| 21 | Branding, breakpoints and CSS approach (no brand assets supplied) | Phase 6 readiness report §4 | Placeholder palette in CSS variables (`frontend/src/styles/tokens.css`): coffee brown `#6B4226`, cream `#FFF8F0`, success `#2E7D32`, system font stack, WCAG AA contrast; swap when the café supplies branding. Breakpoints: < 600 px one column + sticky basket bar, 600–1024 px two columns, > 1024 px 3–4 columns + basket side panel. Plain CSS modules + variables, no UI component library (NFR3). Design doc: `docs/ui-design.md`, flow `docs/diagrams/12-screen-flow.mmd`. (auto-decided by orchestrator, review) |
| 22 | Phase 7 frontend structure, API gaps and Stripe on the client (the implement prompt referred to the readiness report's recommendations) | Phase 7 readiness report (`build-logs/phase-07/01-readiness.md`) | Used the readiness report. Backend: `BasketOut.can_checkout` computed in the service (FR14 stays server-side); `POST /api/orders/{id}/ratings` + `is_rated` built now (`RatingService`); no `table_number` on `OrderOut` (header uses the session's). Frontend: `react-router-dom` `createBrowserRouter` (`src/routes.tsx`), React Context + `useState` for session/basket/toast (no state library), Vite dev proxy `/api` → `localhost:8000` (same-origin cookie). No Stripe.js: `window.location.assign(checkout_url)` to hosted Checkout (NFR8). Deviations: API types are **hand-written** (`src/api/types.ts`) because `openapi-typescript` doesn't support TypeScript 6; `src/api/types.test.ts` compares every field list with `backend/openapi.json` (regenerate with `python -m app.export_openapi`). Styles are plain global CSS (`src/styles/app.css` + `tokens.css`), not CSS modules. Rating input selects a star and then "Send rating" (not submit-on-tap) so keyboard arrow keys can't send a rating by accident. If a QR landing is the first page loaded, the cookie check is skipped (the new session would otherwise be overwritten by a slower check). Stripe cancel (`/basket?order={id}`) shows "Payment not completed" with a link to the order. (auto-decided by orchestrator, review) |
| 23 | Phase 8 admin frontend structure and API gaps (the implement prompt referred to the readiness report's recommendations) | Phase 8 readiness report (`build-logs/phase-08/01-readiness.md`) | Used the readiness report. Backend: `GET /api/admin/menu-items` now returns `categories: [{code, label}]` (built from `MenuCategory` + `CATEGORY_LABELS`; the form keeps a fixed-6 fallback), and `UnresolvedPaymentOut` gains `table_number` (from the order; no schema change, so `diagrams/10` is unchanged). Frontend: `/admin` routes have their own `AdminRoot` (toast + `AdminAuthProvider`) and never load the customer session/basket; `AdminLayout` guards them (`GET /api/admin/me`: 401 → `/admin/login`, 403 → "Not authorised"). Any 401 `auth_required` mid-use goes to login with "Your session has ended, please log in again"; no client-side timer (the server decides expiry). `ApiError.retryAfter` reads `Retry-After` for the 429 "m:ss" countdown. Edit has no single-item GET, so it loads the list and picks the item (missing → "This item no longer exists"). The delete token is held only in the modal; 409/428 → "This confirmation expired. Please confirm again." and a fresh token is fetched silently. The optional `/admin/orders` page is built (one `GET /reconciliation` call; [Retry POS] per order; the items page badge uses `GET /orders/undelivered` and hides itself on any error). Deviations from `ui-design.md` §7.3: Description and Image URL are marked required (*) because the backend requires them; "Discard changes?" uses `window.confirm` on the in-app Cancel/← Items buttons only (browser back isn't blocked). Price stays a string end to end ("2.5" is sent as "2.50", padded without float arithmetic). (auto-decided by orchestrator, review) |
| 24 | Phase 9 GDPR: how long are customer details kept, and where is the privacy notice? | NFR12, readiness report | 12 months (assumed; café must confirm). A daily APScheduler job (`app/jobs/retention.py`, `CUSTOMER_DATA_RETENTION_DAYS=365`) overwrites `customer_name`/`customer_email` with "Anonymised"/`anonymised@example.invalid` and clears `customer_phone` and `notes` on older orders; totals, items and payment/POS status are kept. Anonymised orders never get a receipt. No schema change. Plain-English privacy notice at `/privacy` (no session needed), linked from checkout in a new tab; legal wording needs the café's review. (auto-decided by orchestrator, review) |
| 25 | Phase 9 tooling, production run and hardening choices | Phase 9 readiness report | Locust (load), Playwright (Chromium/Firefox/WebKit + Pixel 7/iPhone 15 emulation) and a Playwright CDP throttle matching Lighthouse "Slow 4G" instead of the Lighthouse CLI; all kept under `tests/nfr/` (own `package.json`; Python tools in `tests/nfr/requirements.txt`, not CI). New `PAYMENT_PROVIDER=stripe|fake` setting so a running server can take fake payments (refused in production). Run with **one uvicorn worker**: it met NFR1/NFR4 with a wide margin (p95 300 ms), and keeps the in-process admin login rate limiter correct, so the limiter stays in-process; Phase 10 must deploy a single worker or move the limiter to the database. Security headers middleware (nosniff, frame DENY, no-referrer, Permissions-Policy, COOP, strict CSP except `/docs`, `no-store` on admin, HSTS behind `HSTS_ENABLED`). Production refuses a placeholder or < 32-char `SECRET_KEY`. CI gains pip-audit and a frontend job with `npm audit --omit=dev`. Results are indicative (laptop + Docker). (auto-decided by orchestrator, review) |
| 26 | Menu item image upload (deferred in Open question 16): endpoint, storage, CSRF for a non-JSON admin write, and adding an item before its photo exists | Image upload request (FR18, UC-12/13) | `POST /api/admin/menu-items/{id}/image` (multipart field `file`, `menu.update` permission), on its own router because the main admin router only accepts JSON. CSRF for this route: allowed `Origin` if sent, `multipart/form-data`, and `X-Requested-With: XMLHttpRequest` (a cross-site form can't add it); checked after 401/403. The body is parsed in the handler after those checks (FastAPI would parse an `UploadFile` parameter first). `MenuImageService` reads at most `MAX_UPLOAD_MB` (default 5; a larger declared `Content-Length` is refused first), accepts only what Pillow detects as JPEG/PNG/WebP (SVG and others 415), refuses >40 MP or damaged files (400), applies EXIF rotation, re-encodes from pixels only (no EXIF/GPS/text), shrinks to `IMAGE_MAX_WIDTH` (1200). `ImageStorage` interface + `LocalImageStorage` (`UPLOAD_DIR/menu/<uuid4>.<ext>`, served by a `StaticFiles` mount at `MEDIA_URL_PREFIX`=/media; Vite proxies it). Save file → commit `image_url` (new file deleted if the commit fails) → delete the old file only if it was our upload and no item uses it (a failed delete is logged). PATCH to a URL also deletes the replaced upload. `image_url` stays VARCHAR(255) NOT NULL (no migration): `MenuItemCreate.image_url` is optional and defaults to `/images/menu/placeholder.svg`, so Add = create then upload. Seed items now link to illustrations in `frontend/public/images/menu/*.svg` (re-seeding updates the old non-existent `.jpg` paths). Limitation: local disk isn't shared or persistent on hosts with temporary filesystems; chunked uploads without `Content-Length` are spooled by Starlette before the limit applies, so set a body limit on the reverse proxy. (user-approved plan) |

---

## Notes

_Add your own notes, decisions and blockers here._
