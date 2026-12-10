# Phase 7: Customer frontend - build log

## 1. Overview

- **Goal:** build the customer-facing React app: QR landing, menu and search, item page, basket, checkout (Stripe hosted redirect), order confirmation and rating, on top of the Phase 6 UI design.
- **Outcome:** the customer frontend was built, with 68 Vitest tests passing, and the backend suite and ruff passing. The browser end-to-end check was not run.
- **Final status:** implement **PASS** (second attempt), test **WARN** (E2E not run, so Phase 7 is not ticked in `docs/BUILD_PLAN.md`). The first implement attempt ended **FAIL** because the session hit its usage limit.
- Source logs: [RUN_LOG phase 7 section](../../build-logs/RUN_LOG.md).

## 2. Branch and commits

Branch `feat/phase-7-customer-frontend`, based on `docs/phase-6-ui-design`.

| Commit | Message | Step | Notes |
|---|---|---|---|
| `b891b90` | `feat(phase-7): customer frontend` | implement (attempt 1) | Body: "Session did not end with a STATUS block". 40 files, backend API/ratings work plus frontend API, state and shared components |
| `1fda344` | `feat(phase-7): customer frontend` | implement (attempt 2) | 34 files, 3649 insertions, 437 deletions. Pages, routes, styles, tests, BUILD_PLAN update |

The readiness and test steps made no commits.

## 3. Readiness findings

Readiness result: **PASS**, no blockers ([01-readiness report](../../build-logs/phase-07/01-readiness.md), prompt [01-readiness.prompt.md](../../build-logs/phase-07/01-readiness.prompt.md)).

| Type | Finding |
|---|---|
| Warning (Gap A) | `BasketOut` has no `can_checkout`, which ui-design §5.4 needs |
| Warning (Gap B) | Ratings endpoint and `is_rated` missing (planned in Phase 7, Open question 19). Needs tests, paid orders only |
| Warning | `customer_name`/`customer_email`/`customer_phone` lengths should match ui-design §5.5 (100/254/30) |
| Warning | Vite proxy and `openapi-typescript` are new tooling; template `App.tsx`/`App.css`/assets to be replaced |
| Warning | `npm install` needs network access |
| Optional gap (Gap C) | `OrderOut` has no `table_number`; fall back to session table number |

## 4. Decisions made

All decisions below were made by the orchestrator, not a human. **Review each one.** The implement report says they are recorded as Open question 22 in `docs/BUILD_PLAN.md`, marked "auto-decided by orchestrator, review".

| # | Decision | Source | Flag |
|---|---|---|---|
| D1 | Add `can_checkout` to `BasketOut` on the server, not in the UI | Readiness | Auto, review |
| D2 | React Context + `useReducer` for session and basket; no state library | Readiness | Auto, review |
| D3 | Vite dev proxy `/api` to `localhost:8000` for same-origin cookies | Readiness | Auto, review |
| D4 | Hand-written API types instead of `openapi-typescript`, because it doesn't support TypeScript 6. A Vitest check compares field lists with `backend/openapi.json` | Implement | Auto, review (replaces readiness recommendation) |
| D5 | No Stripe.js; redirect to `checkout_url` (hosted Checkout, Open question 17) | Readiness | Auto, review |
| D6 | Skip `table_number` on `OrderOut`; use session table number | Readiness | Auto, review |
| D7 | Plain global CSS (`tokens.css` + `app.css`), not CSS modules | Implement | Auto, review |
| D8 | Rating is chosen with a star, then "Send rating" is pressed. Arrow keys can't send a rating by accident | Implement | Auto, review |
| D9 | When a QR landing is the first page loaded, skip the startup session check so it can't overwrite the new session | Implement | Auto, review |
| D10 | Returning from a cancelled Stripe payment (`/basket?order=…`) shows "Payment not completed" with a link to the order | Implement | Auto, review |
| D11 | Ticked two Phase 4 confirmation-screen items that waited on Phase 7 screens | Implement | Auto, review |
| D12 | Missing E2E treated as WARN, not blocking; Phase 7 tick left for a human or a later run | Test | Auto, review |
| D13 | Three `react-hooks/set-state-in-effect` lint hits silenced with disable comments, judged false positives | Implement | Auto, review |

## 5. What was implemented

| Area | Files | What they do |
|---|---|---|
| Backend (commit `b891b90`) | `backend/app/services/ratings.py`, `backend/app/api/orders.py`, `backend/app/api/errors.py`, `backend/app/services/errors.py`, `backend/app/schemas/basket.py`, `backend/app/schemas/checkout.py`, `backend/app/services/basket_checkout.py` | Ratings service and endpoint, `can_checkout` on basket, error mapping |
| OpenAPI export | `backend/app/export_openapi.py`, `backend/openapi.json` | Exports the schema used to check frontend types |
| Tests (backend) | `backend/tests/integration/test_phase7_api.py` | Phase 7 API integration tests |
| API client | `frontend/src/api/client.ts`, `session.ts`, `menu.ts`, `basket.ts`, `checkout.ts`, `orders.ts`, `navigation.ts`, `types.ts` | Typed `fetch` wrapper with `credentials: 'include'` and an `ApiError`; one module per area |
| State | `frontend/src/state/` (session, basket, toast providers and contexts) | Session status (`loading`/`active`/`expired`/`none`) and basket from API responses only |
| Shared components | `frontend/src/components/` (AppHeader, Banner, BasketBar, BasketPanel, ItemCard, Money, QuantityStepper, Spinner, StarInput, StarRating, Toast, UnavailableBadge, FullPageMessage) | Screen building blocks. Unavailable items get a text badge, not colour only |
| Layouts and routes | `frontend/src/routes.tsx`, `layouts/RootLayout.tsx`, `layouts/CustomerLayout.tsx` | `/t/:qrRef`, `/menu`, `/item/:id`, `/basket`, `/checkout`, `/order/:id`, 404 |
| Pages | `frontend/src/pages/` (QrLanding, MenuPage, ItemPage, BasketPage, CheckoutPage, OrderPage, NotFound) | Customer screens and their loading, empty, error and offline states |
| Lib | `frontend/src/lib/checkoutValidation.ts`, `hooks.ts`, `frontend/src/lib/format.ts` | Checkout form validation, page data hooks, formatting |
| Styles | `frontend/src/styles/tokens.css`, `app.css` | Design tokens and mobile-first styles |
| Removed | Vite template `App.css`, `index.css`, `assets/*` | Unused template files |

Order page behaviour: re-checks a pending payment every 3 s for up to 60 s; shows paid, POS-pending, unresolved and declined-with-retry states.

## 6. Testing

**Ran in the implement and test steps:**

| Check | Result |
|---|---|
| Vitest (`vitest run`) | 68 tests in 7 files, passed |
| `eslint .` | Clean (after the fixes in section 7) |
| Typecheck and `npm run build` | Clean, JS about 109 kB gzipped |
| Backend `pytest` | 379 passed, 1 skipped (the Stripe test that needs a real `sk_test_` key) |
| `ruff check` and `ruff format --check` | Clean |
| `backend/openapi.json` re-export | Unchanged, so current |
| Playwright E2E (scan, 2 items, quantity change, checkout, Stripe test card, confirmation) | **Not run**: no Playwright config, and it needs the full stack and Stripe test keys |

**Requirement to test mapping** (from the test step; all are Vitest tests and passed):

| Requirement / check | Test | Result |
|---|---|---|
| FR3 grouped menu, empty categories hidden | `test_fr3_shows_items_grouped_by_category_and_hides_empty_ones` | PASS |
| FR8 search, debounce, no-results message | `test_fr8_search_is_debounced_and_shows_the_api_empty_message` | PASS |
| FR6 unavailable item can't be added | `test_fr6_unavailable_item_cannot_be_added` | PASS |
| FR13 totals from API after quantity change | `test_fr13_totals_are_displayed_from_the_api_response_after_a_quantity_change` | PASS |
| FR14 empty basket disables checkout | `test_fr14_empty_basket_cannot_checkout` | PASS |
| Client Q1 name and email required | `test_client_q1_name_and_email_are_required_before_anything_is_sent` | PASS |
| FR1 invalid QR shows help | `test_fr1_invalid_qr_code_shows_help` | PASS |
| UC-10 declined payment can be retried | `test_uc10_declined_payment_can_be_retried_by_the_customer` | PASS |
| Diagram 08 unresolved payment has no retry button | `test_diagram08_unresolved_payment_has_no_retry_button` | PASS |
| Diagram 08 paid, POS pending message | `test_diagram08_paid_but_pos_pending_shows_the_status_message` | PASS |
| Q14 reload restores session and basket | `test_q14_reload_restores_session_and_basket_from_the_server` | PASS |
| E2E full purchase flow | none run | NOT RUN |

Prompt files: [03-implement](../../build-logs/phase-07/03-implement.prompt.md), [04-test](../../build-logs/phase-07/04-test.prompt.md).

## 7. Errors and fixes

| # | Step | Symptom | Cause | Fix |
|---|---|---|---|---|
| E1 | Implement attempt 1 (`02`) | Step FAIL, no STATUS block; session stopped | Usage limit reached ("5-hour limit"). The report file contains only the limit message | Operator chose quit; run resumed next day. Partial work committed as `b891b90` |
| E2 | Implement attempt 1 (`02`) | `cd backend` failed ("No such file or directory") | Not recorded in the log | Not recorded in the log |
| E3 | Implement attempt 2 (`03`) | `cd frontend` failed, then a Vitest run failed | Not recorded in the log (the shell failed on `cd`) | Reran without `cd`; then Vitest test failures fixed with edits to `BasketPage.tsx`, `RootLayout.tsx`, `OrderPage.test.tsx`. The log does not record the exact failure text or cause |
| E4 | Implement attempt 2 (`03`) | ESLint `set-state-in-effect` and fast-refresh export errors | React Compiler rule violations | Moved checkout validation to `lib/checkoutValidation.ts`; keyed menu results by request; time limit checked inside timer callback. Three remaining hits were silenced with explained disable comments |
| E5 | Implement attempt 2 (`03`) | `python -m app.export_openapi --help` wrote a file named `--help` | `--help` was taken as an output filename | File deleted; schema re-exported correctly |
| E6 | Implement attempt 2 (`03`) | A Python one-liner printing BUILD_PLAN lines failed with `UnicodeEncodeError` on `→` | Windows console codec `cp1252` | Switched to the Read tool and continued |
| E7 | Test (`04`) | `cd frontend` failed twice | Working directory problem in the shell | Reran `npm run build` and `npm run lint` directly; tests run earlier |

## 8. Permission denials / tooling problems

| Step | Denied command | Effect |
|---|---|---|
| Implement attempt 1 (`02`) | A `wc -l` pipeline over many files | Not performed |
| Implement attempt 2 (`03`) | A `wc -l` over frontend files | Not performed |
| Implement attempt 2 (`03`) | `npm run lint` piped through `grep` and `head` | Not performed; ESLint was run another way (`npx eslint . --format unix`) |
| Implement attempt 2 (`03`) | `git -C .. status --short` | Not performed; `git status --short` run from the repo root instead |

No web search or other tool problems were recorded.

## 9. AI assistance

| Step | Prompt | Output | How it was checked or changed |
|---|---|---|---|
| Readiness | [01-readiness.prompt.md](../../build-logs/phase-07/01-readiness.prompt.md) | Gap analysis and recommendations | Accepted as the basis for implementation. Decisions D1–D6 are based on it |
| Implement 1 | [02-implement.prompt.md](../../build-logs/phase-07/02-implement.prompt.md) | Backend and API client work, committed as `b891b90`. Ended at the usage limit with no report | Not checked: the report holds only the limit message. Its partial output was completed by the implement 2 step |
| Implement 2 | [03-implement.prompt.md](../../build-logs/phase-07/03-implement.prompt.md) | Pages, routes, styles, tests, BUILD_PLAN update (`1fda344`) | Checked by the test step and by the test results: 68 Vitest, lint, build, backend suite, ruff |
| Test | [04-test.prompt.md](../../build-logs/phase-07/04-test.prompt.md) | Requirement-to-test table, WARN verdict | Verified: Vitest, build and lint results re-run. E2E identified as not run |
| Summary | [05-summary.prompt.md](../../build-logs/phase-07/05-summary.prompt.md) | This document | Written from the RUN_LOG, the final reports and `git log --stat` |

## 10. Outstanding issues and follow-ups

- **Browser E2E not run.** The purchase flow with a Stripe test card is untested end to end. Set up Playwright and run it once the stack and `sk_test_` key are available.
- **No real Stripe test-mode payment.** Same blocker as Phase 4 (no `sk_test_` key).
- **No manual browser check** against the live backend.
- **Privacy notice missing.** Checkout shows plain text where ui-design puts a privacy link. Phase 10.
- **Optional `table_number` on `OrderOut` skipped.** The header uses the session table number instead.
- **Three lint rules disabled** (`react-hooks/set-state-in-effect`) with explained comments. Worth a review.
- **Phase 7 not ticked** in `docs/BUILD_PLAN.md` until the E2E check runs.
- **Auto-decided items D1–D13** need human review (Open question 22).
- **Hand-written API types** (D4) can drift from the backend. The Vitest comparison against `backend/openapi.json` guards this, but a generator should be reconsidered when `openapi-typescript` supports TypeScript 6.
