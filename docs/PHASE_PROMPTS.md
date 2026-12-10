# Phase Prompts — Alfie's Café

Copy-paste prompts for working through `docs/BUILD_PLAN.md` with an AI coding assistant (written for Claude Code, which reads `CLAUDE.md` automatically).

Each phase has three prompts, run in order and in a **fresh session per prompt** where possible:

1. **Readiness check** reads the docs and repo and reports blockers. It writes no code.
2. **Implement** builds only that phase's unticked tasks.
3. **Test & verify** runs and adds tests, checks the work against the requirements, and updates the plan.

Rules that apply to every prompt are in `CLAUDE.md`, so they aren't repeated below.

**To keep token use down:** run each prompt in a fresh session (`/clear` between them). Use `docs/REQUIREMENTS.md`, never the full design spec. Use a cheaper model for readiness and test steps (e.g. `/model sonnet`) and your strongest model only for implement and fix steps. Replace `<...>` placeholders before running. Save each prompt and a short summary of its result. The stage two report has an "AI-Assistance Throughout Implementation" section that needs them.

---

## How to use the results

- If a **readiness check** reports a **BLOCKER**, resolve it first: answer the open question in `BUILD_PLAN.md`, or decide to defer it. Then re-run the check or go straight to Implement.
- If **Test & verify** reports failures, paste the report back into a new Implement session: *"Fix the failures below without changing the tests unless a test is wrong. Explain any test you change."*
- Commit after each green Test & verify run, e.g. `Phase 2: basket service (FR10–FR13)`.

---

## Phase 0 — Environment setup

### 0.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 0) and docs/diagrams/05-software-architecture.mmd, then inspect the repository.

Do not write or change any code. Report:
1. Which Phase 0 tasks are already done in the repo (with evidence: file paths, config, versions) and which are not.
2. Whether the folder layout matches the layered architecture in diagram 05 (presentation / business services / data access).
3. Whether the commands listed in CLAUDE.md actually exist and would work (check package.json scripts, requirements files, docker-compose.yml).
4. The Python web framework decision (Open question 8): if undecided, compare FastAPI, Flask and Django for THIS project in a short table (decimal handling, async, testing, admin auth, Stripe webhooks, learning curve) and recommend one.
5. A list of BLOCKERS (must fix before implementing) vs WARNINGS (can proceed).
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 0.2 Implement
```
Implement the unticked Phase 0 tasks in docs/BUILD_PLAN.md using <FRAMEWORK> for the backend.

- Scaffold backend/ with the package layout from diagram 05: app/api (routes), app/services (qr_table, menu, basket_checkout, orders, auth), app/data (DB session, repositories), app/main.py, tests/.
- Add a health-check endpoint (GET /health) that also checks the DB connection.
- Add docker-compose.yml (Postgres, plus a separate test database), .env.example, .gitignore, ruff config, pytest config.
- Make sure the frontend has strict TypeScript, ESLint and Vitest set up.
- Update the Commands section of CLAUDE.md so every command is real.
Do not implement any business features yet. Tick completed tasks in BUILD_PLAN.md.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 0.3 Test & verify
```
Verify Phase 0 from a clean state:
1. Run every command in CLAUDE.md's Commands section and report pass/fail for each.
2. Add and run a pytest test that calls GET /health and passes against the Docker database.
3. Add and run one trivial Vitest test so the frontend test runner is proven.
4. Run ruff check and npm run lint.
Report results as a table (command | result | notes). Tick Phase 0 in BUILD_PLAN.md only if everything passes; otherwise list what failed.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 1 — Data layer

### 1.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 1 and Open questions), docs/diagrams/10-entity-relationship-diagram.mmd, docs/diagrams/06-class-diagram.mmd, and the Data dictionary section of docs/REQUIREMENTS.md.

Do not write code. Report:
1. Every inconsistency between the ERD, the data dictionary and the class diagram (missing columns, type mismatches, cardinality differences, naming differences).
2. Columns the later phases need that the ERD lacks: check diagrams 03 and 08 (POS delivery status), client Q1 (customer name/email/phone), ratings, soft delete.
3. The status of Open questions 1, 3, 4, 9, 10, 11 and 12, and for each one whether it BLOCKS the schema or can be decided now with a reversible default. Suggest that default.
4. A proposed final table list with columns, types and constraints, as a Markdown table, for me to approve before implementation.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 1.2 Implement
```
Implement Phase 1 of docs/BUILD_PLAN.md using the schema I approved below:

<PASTE APPROVED SCHEMA OR "use the proposal from the readiness check, with these changes: ...">

- Use Alembic (or the framework's migration tool) for one initial migration. Every constraint from the data dictionary must be a real DB constraint (CHECK, UNIQUE, FK, NOT NULL, DEFAULT).
- Money columns are NUMERIC(10,2) and map to Decimal in Python.
- Write ORM models/repositories in app/data that match diagram 10 table names and diagram 06 class names (snake_case).
- Write a seed script with one menu, at least 2 items per category (at least 2 unavailable), 10 tables with QR references, and one manager whose password is hashed from an env var.
- Update docs/diagrams/10-entity-relationship-diagram.mmd if the schema now differs from it, and record the decisions in BUILD_PLAN.md's Open questions table.
Tick completed tasks.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 1.3 Test & verify
```
Test Phase 1 against the test database:
1. Migration runs upgrade → downgrade → upgrade cleanly.
2. One test per constraint proving the DB rejects bad data: negative price, quantity 0, rating outside 1–5, duplicate qr_reference, second basket for the same session, invalid category, invalid payment status.
3. Repository tests: create/read for every table. Saving and loading a price keeps it as a Decimal with no float drift (e.g. 2.10 + 0.20 == 2.30).
4. Seed script runs twice without errors (idempotent) and loads the expected counts.
5. mmdc renders diagrams/10 without errors.
Report a table: test | requirement/constraint | result. Tick Phase 1 only if all pass.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 2 — Customer core: table, menu, basket

### 2.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 2), FR1–FR13 and UC-1 to UC-8 in docs/REQUIREMENTS.md, docs/diagrams/07-sequence-qr-basket.mmd, and the top half of docs/diagrams/03-activity-main-workflow.mmd (up to checkout).

Do not write code. Report:
1. Confirmation that Phase 1 is complete (models/repositories exist for cafe_table, customer_session, menu, menu_item, basket, basket_item). List anything missing.
2. A proposed API contract for Phase 2 (method, path, request, response, error codes) covering every task, mapped to FR/UC IDs.
3. How the customer session will be identified on each request (cookie vs header vs token) and how it survives a lost connection (client Q14, NFR9).
4. Which service-layer methods from diagram 06 (Menu, MenuItem, Basket, BasketItem, CustomerSession, Table) will exist, and where.
5. BLOCKERS vs WARNINGS.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 2.2 Implement
```
Implement Phase 2 of docs/BUILD_PLAN.md using the API contract below:

<PASTE APPROVED CONTRACT>

- Business rules live in app/services only: table validation, the availability check (FR6), quantity > 0, server-side Decimal subtotal/total recalculation on every basket change (FR13).
- Follow the order of calls in diagram 07: startSession → validateReference → menu → addItem → isAvailable → recalculate.
- Invalid QR reference returns a clear error and creates no session.
- Search matches name or description, case-insensitive. Filter by category. An empty result returns 200 with an empty list and a message (FR8).
- FR9 (popular items) is optional: skip it unless all Musts are done.
Tick completed tasks.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 2.3 Test & verify
```
Test Phase 2. Name each test after its requirement (e.g. test_fr6_unavailable_item_cannot_be_added).
Required cases:
- FR1/FR2: valid QR → session + table. Unknown QR → error, no session row created.
- FR3–FR5: menu lists every category. Item detail returns name, image, description, price, rating.
- FR6: adding a disabled item is rejected and the basket is unchanged.
- FR7/FR8: search by name, by keyword, case-insensitive. Category filter. No-results message.
- FR10–FR13: add, add the same item again (quantity merges), update quantity, set quantity 0 or negative (rejected), remove. Totals correct with Decimal after every step.
- NFR9/Q14: basket is returned unchanged when the same session reconnects.
- Session isolation: session A can't read or modify session B's basket.
Then walk through diagram 07 and confirm each message/branch is covered by a test; list any that aren't.
Report: requirement | test(s) | result. Tick Phase 2 only if all Musts pass.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 3 — Admin authentication & menu management

### 3.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 3 and Open questions 12–13), FR18, FR19, NFR7, UC-11 to UC-14 (from docs/REQUIREMENTS.md), docs/diagrams/04-activity-admin-workflow.mmd and docs/diagrams/09-sequence-auth-admin.mmd.

Do not write code. Report:
1. Whether Open question 12 (hard vs soft delete) and 13 (edit item/price) are decided. If not, explain the consequences of each option for order history and FK constraints, and recommend one.
2. Proposed auth approach: password hashing library, session cookie vs JWT, expiry, CSRF if cookies are used, login rate limiting. Justify against NFR7.
3. Proposed admin API contract mapped to UC IDs, including how the two-step "request confirmation → confirm" delete works (FR19, diagram 09).
4. How the per-action permission check in diagram 09 maps to the manager.role column.
5. BLOCKERS vs WARNINGS.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 3.2 Implement
```
Implement Phase 3 of docs/BUILD_PLAN.md using these decisions:
- Delete strategy: <hard/soft>
- Edit item: <yes/no>
- Auth: <approach from readiness check>

Requirements:
- An auth service module that every admin route depends on, with no auth logic duplicated in routes (design principle: reusability).
- Authenticate first, then check authorisation per action, as in diagram 09: 401 if not logged in, 403 if logged in without permission.
- Add item, edit item (if approved), disable/enable item, delete item with an explicit confirmation step.
- Validation: price >= 0 as Decimal, valid category, required fields.
- Disabled items stay visible to customers but can't be added (link to FR6 behaviour from Phase 2).
- Update diagrams 04 and 09 if you add the edit-item branch or change the delete behaviour.
Tick completed tasks.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 3.3 Test & verify
```
Test Phase 3:
- NFR7: every admin endpoint returns 401 without auth. Loop over all admin routes automatically so new routes can't be missed.
- Permission: a manager with an insufficient role gets 403.
- Login: correct password works, wrong password fails, the password is stored only as a hash, and rate limiting kicks in after N failures.
- UC-12: added item appears in the customer menu.
- UC-14: disabled item shows as unavailable to customers and can't be added to a basket (cross-check with the Phase 2 endpoint).
- FR19 / UC-13: delete without confirmation does nothing. Delete with confirmation removes or soft-deletes the item. An existing order containing the item still loads correctly.
- Edit (if built): price change doesn't alter unit_price on existing orders or baskets already priced.
Walk through every branch of diagrams 04 and 09 and list any without a test.
Report requirement | test(s) | result. Tick Phase 3 only if all pass.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 4 — Checkout & payment

### 4.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 4 and Open questions 2, 3, 9), FR14–FR17, NFR8, NFR9, UC-9, UC-10 (from docs/REQUIREMENTS.md), docs/diagrams/08-sequence-checkout-payment-pos.mmd and the checkout half of docs/diagrams/03-activity-main-workflow.mmd.

Do not write code. Report:
1. Whether Phases 1–2 provide everything checkout needs (basket service, customer details columns, payment table, payment status values).
2. Stripe integration choice (Checkout Session vs Payment Element + PaymentIntent). Explain how each keeps card data off our server (NFR8) and which supports the payment methods in Open question 2.
3. A state diagram (Mermaid) for order + payment statuses covering approved, declined, unknown → verified, unresolved, and retry. This should become a new docs/diagrams/11-order-payment-states.mmd once approved.
4. Idempotency plan: idempotency keys on provider calls, handling duplicate webhooks, avoiding double charges (diagram 08 "avoid automatic duplicate payment").
5. What test-mode keys/webhook tooling (Stripe CLI) are needed locally.
6. BLOCKERS vs WARNINGS.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 4.2 Implement
```
Implement Phase 4 of docs/BUILD_PLAN.md using <Stripe approach> and the approved state diagram (save it as docs/diagrams/11-order-payment-states.mmd).

Follow diagram 08 exactly:
- Checkout summary blocks an empty basket (FR14) and returns items and the final total (FR15).
- Collect name + email (required) and phone (optional). Collect notes (FR16).
- Just before payment, check the basket and item availability again (diagram 03). If they fail, return the reasons and send the customer back to the basket.
- Order.createOrder(basket) snapshots unit prices into order_item.
- PaymentService wraps Stripe behind an interface, using test keys only. No card data is ever touched or logged.
- Webhook endpoint verifies the Stripe signature, is idempotent, and updates payment + order status.
- Declined: keep the basket and allow retry with a new payment row.
- Unknown/timeout: check with the provider. If still unknown, set status to unresolved and don't charge again.
- Confirmation response: order number + total.
Do NOT call the POS yet. Leave a POSService.submit_paid_order hook that the next phase fills in.
Tick completed tasks.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 4.3 Test & verify
```
Test Phase 4 with a FAKE PaymentService for unit tests and Stripe test mode for one integration test:
- FR14: empty basket checkout is rejected.
- FR15/FR16: summary totals are correct and notes are saved on the order.
- Customer details: missing name/email rejected, phone optional.
- Revalidation: an item disabled between basket and payment blocks the payment with a clear reason.
- Price snapshot: changing a menu price after ordering doesn't change order_item.unit_price.
- Approved → order paid, one payment row.
- Declined → basket intact, retry creates a second payment row, first stays declined.
- Unknown → verify called. Approved-on-verify → paid. Still unknown → unresolved, and no second charge is attempted.
- Webhook: bad signature rejected. The same event delivered twice changes state only once.
- NFR8: grep the codebase and logs for card-number patterns. None are stored or logged.
- Integration: one Stripe test-mode payment with card 4242 4242 4242 4242 end to end.
Walk every branch of diagram 08 (up to the POS call) and diagram 11 and list any without a test.
Report requirement | test(s) | result. Tick Phase 4 only if all pass.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 5 — POS integration & notifications

### 5.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 5 and Open questions 5, 6, 7, 10), FR20, UC-15, client Q9 and Q12 (from docs/REQUIREMENTS.md), and the POS/receipt parts of docs/diagrams/08 and 03.

Do not write code. Report:
1. What is known about the café's POS (Open question 5). If unknown, confirm we will build against a POSService interface + stub, and define that interface (method signatures, payload fields including table number and notes, acknowledgement format, error types).
2. How pos_status is stored and which values it takes (Open question 10).
3. Retry design for undelivered orders: in-process scheduler vs task queue (e.g. APScheduler, Celery, RQ). Recommend the simplest option that meets NFR9 for one café.
4. Email provider options for the receipt (Open question 6) and what the receipt contains. Confirm the receipt is only sent after POS confirmation (diagram 08).
5. What staff see when a paid order fails to reach the POS.
6. BLOCKERS vs WARNINGS.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 5.2 Implement
```
Implement Phase 5 of docs/BUILD_PLAN.md:
- POSService interface + StubPOS (configurable to succeed, fail or time out) + <real adapter if the POS API is known>.
- Only orders whose payment is approved are submitted (FR20). The payload includes table number, items, quantities and notes.
- POS acknowledged → pos_status=confirmed → send the receipt email via an EmailService interface (with a console/fake implementation for dev).
- POS error/timeout → keep the order, set pos_status=pending/failed, return "payment succeeded, POS processing pending" to the customer.
- Retry job for pending/failed POS deliveries, with backoff and a max attempts value. Make sure retries can't create duplicate POS orders (send an idempotency key / order reference).
- Simple reconciliation endpoint/report (admin-only) listing unresolved payments and undelivered POS orders.
Tick completed tasks.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 5.3 Test & verify
```
Test Phase 5 using StubPOS and the fake EmailService:
- FR20: an unpaid/declined order is never sent to the POS. A paid order is sent once, with table number and notes.
- POS confirms → pos_status=confirmed, one receipt email with order number and total.
- POS fails/times out → order kept, customer told processing is pending, no receipt yet.
- Retry job delivers a pending order once the stub recovers. Running the job twice doesn't double-send.
- Max retries exceeded → order flagged on the reconciliation report.
- Reconciliation endpoint requires admin auth.
Walk the POS and receipt branches of diagrams 08 and 03 and list any without a test.
Report requirement | test(s) | result. Tick Phase 5 only if all pass.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 6 — UI design

### 6.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 6), the User Needs, FR3–FR17, NFR5, NFR6, NFR10, client answers Q4, Q5, Q7, Q9 and Q15 in docs/REQUIREMENTS.md, and the API routes implemented in Phases 2–5.

Do not write code. Report:
1. Every screen the customer and admin flows need (derived from diagrams 03 and 04), and the data each screen shows, mapped to the API endpoint that provides it.
2. Any data a screen needs that no endpoint returns yet.
3. Every error/edge state that needs a UI state: invalid QR, no search results, unavailable item, empty basket, revalidation failure, declined payment, unresolved payment, POS pending, access denied, delete confirmation.
4. Open UI decisions (ratings UI, categories shown, branding/colours) that I need to answer.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 6.2 Implement (design)
```
Create the UI design for Phase 6 in docs/ui-design.md:
- A Mermaid flowchart of screen navigation for customer and admin (save as docs/diagrams/12-screen-flow.mmd).
- For each screen: purpose, linked FR/UC IDs, a low-fidelity ASCII or Markdown wireframe at phone width, components, data shown, actions, and every empty/error/loading state from the readiness report.
- Mobile-first breakpoints (phone/tablet/desktop) and an accessibility checklist (contrast, tap target size, labels, focus order).
- An "unavailable" item treatment that is obvious without relying on colour alone (client Q5).
Also fill in the empty "User Interface Design" section of docs/stage-one-design-spec.md with a short summary linking to ui-design.md.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 6.3 Verify
```
Review docs/ui-design.md against the requirements:
1. Traceability table: every customer/admin FR and UC → screen(s). Flag any with no screen.
2. Every state listed in the Phase 6 readiness check has a design. Flag missing ones.
3. Every screen's data is available from an existing endpoint. Flag gaps as Phase 7/8 tasks.
4. Check against NFR5, NFR6 and NFR10, and say for each one whether it passes, with reasons.
5. mmdc renders diagrams/12 without errors.
Then add any gaps as tasks in BUILD_PLAN.md (Phases 7–8) and tick Phase 6.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 7 — Customer frontend

### 7.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 7), docs/ui-design.md, docs/diagrams/12-screen-flow.mmd, and the backend API (routes + response models). Inspect frontend/.

Do not write code. Report:
1. Whether every customer screen in ui-design.md has the endpoints it needs, with exact paths. List gaps.
2. Proposed frontend structure: routes, pages, shared components, API client, state for session + basket (React context vs a library), and how the session is restored after a reload.
3. How TypeScript types will stay in sync with the backend (generated from OpenAPI vs hand-written).
4. How Stripe's frontend element will be loaded so card data goes straight to Stripe (NFR8).
5. BLOCKERS vs WARNINGS.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 7.2 Implement
```
Implement Phase 7 of docs/BUILD_PLAN.md following docs/ui-design.md:
- Routes: /t/:qrRef → menu → item → basket → checkout → confirmation (+ payment-pending and error screens).
- Typed API client. Basket totals are always displayed from API responses, never calculated as the source of truth on the client.
- Every empty/error/loading state from ui-design.md.
- Session + basket restored after a page reload or reconnect (Q14).
- Stripe Payment Element / redirect as decided in Phase 4.
- Mobile-first and accessible (labels, focus, tap targets, unavailable items not marked by colour only).
- Ratings display (1–5 stars, FR5). Rating submission only if Open question 4 was resolved as in scope.
Tick completed tasks.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 7.3 Test & verify
```
Test Phase 7:
- Vitest + React Testing Library: menu renders categories, search and no-results message, unavailable item can't be added, basket quantity update shows the new server total, empty basket disables checkout, checkout form validation (name/email required).
- Mocked API (MSW or similar) for: invalid QR, declined payment, unresolved payment, POS pending. Each shows the designed screen.
- Reload test: basket persists.
- npm run build succeeds with no TypeScript errors. npm run lint is clean.
- Manual/automated E2E (Playwright if available): scan URL → add 2 items → change quantity → checkout → Stripe test card → confirmation.
Report: screen/state | test | result. Tick Phase 7 only if all pass.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 8 — Admin frontend

### 8.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 8), the admin screens in docs/ui-design.md, docs/diagrams/04 and 09, and the Phase 3 and Phase 5 (reconciliation) admin endpoints.

Do not write code. Report:
1. Whether each admin screen has its endpoints. List gaps.
2. How auth state, session expiry and 401/403 responses will be handled in the frontend.
3. How the delete confirmation will work in the UI so it matches the two-step API (FR19).
4. BLOCKERS vs WARNINGS.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 8.2 Implement
```
Implement Phase 8 of docs/BUILD_PLAN.md following docs/ui-design.md:
- Login page. Protected admin routes redirect to login on 401. A 403 shows "not permitted".
- Item list with enable/disable toggles, add/edit form with validation (price as a decimal string, category select), delete with a confirmation dialog.
- Reconciliation view for unresolved payments and undelivered POS orders.
- Logout and session-expiry handling.
Tick completed tasks.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 8.3 Test & verify
```
Test Phase 8:
- Component tests: login error message, redirect on 401, form validation, delete dialog (cancel keeps the item, confirm calls the API).
- E2E: log in → add item → it appears on the customer menu → disable it → customer can't add it → delete it with confirmation.
- No admin page or data is reachable when logged out (try each admin URL directly).
Report: UC | test | result. Tick Phase 8 only if all pass.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 9 — Non-functional testing & hardening

### 9.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 9) and NFR1–NFR12 in docs/REQUIREMENTS.md.

Do not write code. For each NFR, report:
1. How it will be measured (tool, scenario, pass threshold taken from the NFR wording).
2. Whether the app is ready to be measured (e.g. a production-like build and seeded data exist).
3. Anything that can't be measured in this environment and needs a manual check (e.g. Safari on a real iPhone).
Output a test plan table: NFR | method | tool | threshold | automated/manual.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 9.2 Implement
```
Implement the Phase 9 test plan:
- Load test script (Locust or k6) simulating 50 concurrent customers: scan → browse → search → add/update basket → checkout with the fake/test payment. Run it against a production build.
- Performance checks: menu load < 3 s on throttled mobile (Lighthouse or Playwright with network throttling). Add-to-basket p95 < 1 s.
- Cross-browser Playwright run (Chromium, Firefox, WebKit) and responsive viewport checks.
- Security hardening: security headers, input validation review, secrets audit, dependency audit (pip-audit, npm audit), admin rate limiting confirmed.
- GDPR: privacy notice text, data retention rule for customer details, confirm no personal data appears in logs.
Fix issues found. Keep the test scripts in the repo under tests/nfr/.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 9.3 Test & verify
```
Run the full Phase 9 suite and produce docs/nfr-results.md with: NFR | method | threshold | measured result | pass/fail | evidence (file/screenshot/log). For NFR2, also verify that after the load test every paid order has the correct total and items, with no lost or duplicated orders. List remaining manual checks for me. Tick Phase 9 only if every Must NFR passes.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```

---

## Phase 10 — Deployment & report

### 10.1 Readiness check
```
Read docs/BUILD_PLAN.md (Phase 10), docs/nfr-results.md and docs/stage-two-implementation-report.md.

Do not write code. Report:
1. Deployment options suitable for a single café (frontend host, backend host, managed Postgres), with rough monthly cost and HTTPS. Recommend one.
2. What must change for production: env vars, Stripe live keys + webhook, CORS, allowed hosts, DB backups, logging.
3. Which stage two report sections are empty, and what evidence from the repo (tests, nfr-results, BUILD_PLAN, diagrams, saved prompts) each one can draw on.
4. Whether docs/diagrams/*.mmd still match the code. List every mismatch.
Keep the report short: tables instead of prose, no code listings, no more than ~500 words outside tables. List the files the implement step will need to read or change.
```

### 10.2 Implement
```
Do Phase 10:
- Deploy to <chosen host> using test-mode Stripe first. Live keys only after I confirm.
- Generate printable QR codes (PNG/PDF) for each cafe_table.qr_reference pointing at the production URL.
- Fix the diagram mismatches from the readiness check, then re-export every diagram to SVG/PNG for the report.
- Draft the empty sections of docs/stage-two-implementation-report.md (Software Implementation steps per phase, AI-Assistance, Critical Evaluation, Testing, Requirements Verification, Reflection, Conclusion, References), using the evidence listed in the readiness check. Mark anything that needs my own reflection or opinion as [AUTHOR TO COMPLETE] instead of inventing it.
Read only the files the readiness report says are relevant; don't re-explore the repo or re-read docs it already summarised. Don't paste code into your final message; list changed files instead.
```

### 10.3 Test & verify
```
Final verification:
1. Smoke test production: scan a printed QR on a phone → order → test payment → order appears in the POS (or stub) → receipt email.
2. Admin login works over HTTPS only. Admin URLs aren't reachable without login.
3. Requirements verification table in the report: every FR1–FR20 and NFR1–NFR12 → evidence (test name / nfr-results row) → pass/fail/not implemented (with reason).
4. Every [AUTHOR TO COMPLETE] marker is listed for me.
Tick Phase 10 and summarise anything outstanding.
Run tests quietly (`pytest -q --tb=short`, `npm test -- --silent`) and report only failures, not passing output. Keep the final report to the tables asked for plus a short list of problems.
```
