# Phase 8: Admin frontend

## 1. Overview

- **Goal:** build the manager-only admin area (login, item list with enable/disable, add/edit form, confirmed delete, optional orders page) and close two backend gaps found in readiness.
- **Outcome:** implemented in one commit. Backend suite: 381 passed, 1 skipped. Frontend suite: 143 passed across 12 files. Lint, type-check and build pass.
- **Final status:** WARN (from the test step). No browser E2E was run, and the logged-out direct-URL check for each admin page was not run in a browser. The test step left Phase 8 unticked in `docs/BUILD_PLAN.md`, but see the discrepancy in section 10.

## 2. Branch and commits

Branch `feat/phase-8-admin-frontend`, based on `feat/phase-7-customer-frontend`. Commit range `feat/phase-7-customer-frontend..HEAD` contains one commit:

| Hash | Message |
|---|---|
| `ecd8d88` | `feat(phase-8): admin frontend` |

The readiness and test steps made no commits. The diff is 35 files, 3224 insertions and 25 deletions.

## 3. Readiness findings

Readiness result: PASS, no blockers ([01-readiness.md](../../build-logs/phase-08/01-readiness.md)).

| Type | Finding |
|---|---|
| Gap | `GET /api/admin/menu-items` has no `categories` field. The form falls back to the fixed six category codes. |
| Gap | `UnresolvedPaymentOut` has no `table_number`. |
| Gap | No single-item admin GET, so edit loads the list and picks the item. |
| Gap | `ApiError` does not expose `Retry-After`, which the 429 countdown needs. |
| Warning | Backend changes need pytest tests that name their requirement. |
| Warning | A seeded manager account is needed for manual or E2E checks. Tests mock the API instead. |

## 4. Decisions made

Auto-decided, flagged for review:

| # | Decision | Source | Review flag |
|---|---|---|---|
| D1 | Add `categories` to the admin item list and `table_number` to `UnresolvedPaymentOut`. No DB change, so the ERD is unchanged. | Readiness | **Review** |
| D2 | Build the optional `/admin/orders` page, since its endpoints already existed. | Readiness | **Review** |
| D3 | Use a separate `AdminAuthProvider`, not the customer session context. Admin 401 `auth_required` redirects to login. | Readiness | **Review** |
| D4 | Edit loads the item from the list endpoint instead of adding a new endpoint. | Readiness | **Review** |
| D5 | The delete token is held only in modal state, with a silent re-request on 409/428. | Readiness | **Review** |
| D6 | Description and Image URL are required in the form, because the backend requires them. This differs from `docs/ui-design.md` §7.3. | Implement | **Review** |
| D7 | "Discard changes?" uses `window.confirm` on the in-app Cancel and back buttons only. Browser back is not blocked. | Implement | **Review** |
| D8 | A 429 without `Retry-After` defaults the countdown to 60 seconds. | Implement | **Review** |
| D9 | Category select placeholder reads "Select…" so it does not repeat the error text. | Implement | Minor |
| D10 | Admin routes have their own root (toast + admin auth) and never load the customer session or basket. | Implement | Minor |
| D11 | Did not add an E2E framework (Playwright/Cypress), to avoid unrequested dependencies. | Test | **Review** |
| D12 | Left Phase 8 unticked in `BUILD_PLAN.md` because the E2E and direct-URL checks could not run. | Test | **Review** (see section 10) |

## 5. What was implemented

**Backend**

| File | Purpose |
|---|---|
| `app/schemas/admin.py`, `app/api/admin.py` | Category options added to the admin item list. |
| `app/schemas/admin_orders.py`, `app/api/admin_orders.py`, `app/data/repositories/order_repository.py` | `table_number` added to unresolved payments. |
| `openapi.json` | Regenerated. |

**Frontend**

| File | Purpose |
|---|---|
| `api/admin.ts`, `api/client.ts`, `api/types.ts` | Admin API calls; shared client gains an auth-error handler and `Retry-After` support. |
| `state/AdminAuthProvider.tsx`, `state/adminAuthContext.ts` | Manager state: loading, authed, anon, forbidden. |
| `layouts/AdminRoot.tsx`, `layouts/AdminLayout.tsx` | Route guard, expiry redirect, 403 "Not authorised" page. |
| `pages/admin/AdminLoginPage.tsx` | Login, 401 handling, 429 countdown, 422 inline errors. |
| `pages/admin/AdminItemsPage.tsx` | Item list, enable/disable toggles, category filter, Orders badge. |
| `pages/admin/AdminItemFormPage.tsx`, `lib/itemValidation.ts` | Add/edit form and client-side validation; price kept as a decimal string. |
| `components/ConfirmDeleteModal.tsx` | Delete confirmation with focus trap and Esc. |
| `pages/admin/AdminOrdersPage.tsx` | Paid orders the POS has not confirmed (Retry POS) and unresolved payments. |
| `components/Toggle.tsx`, `components/NotAuthorised.tsx`, `layouts/…`, `routes.tsx`, `styles/app.css`, `lib/format.ts` | Supporting UI. |

## 6. Testing

**Ran:** frontend `npm test` (Vitest), backend `pytest`, `ruff`, `eslint`, `tsc -b`, `npm run build`.

**Counts:** Backend 381 passed, 1 skipped (not investigated). Frontend 143 passed, 12 files.

| UC / Req | Test | Result |
|---|---|---|
| UC-11 | Wrong password shows generic error and clears password (`AdminLoginPage.test.tsx`) | PASS |
| UC-11 / NFR7 | 401 or session expiry mid-use redirects to login with message | PASS |
| UC-11 / NFR7 | Logged-out admin page redirects to login (component test) | PASS |
| UC-12 | Form validation before send; price as decimal string; server price error on field | PASS |
| UC-13 / FR19 | Delete dialog: cancel/Esc sends nothing; confirm removes row; expired token renewed | PASS |
| UC-14 | Enable/disable toggles call API; failed toggle keeps old state | PASS |
| FR20 | Orders page: Retry POS updates or removes row | PASS |
| UC-12 to UC-14 / FR6 | Backend API: add item visible to customers; disabled item cannot be added to basket; delete needs confirmation | PASS |
| NFR7 | `test_nfr7_admin_routes_reject_unauthenticated`, `test_nfr7_admin_routes_reject_forged_cookie` | PASS |
| UC-11 | Browser E2E: login → add → customer menu → disable → delete | NOT RUN |
| NFR7 | Each `/admin/*` URL opened directly while logged out, in a browser | NOT RUN |

## 7. Errors and fixes

| Step | Symptom | Cause | Fix |
|---|---|---|---|
| Implement | Bash heredoc append to `app.css` denied | Permission system (see section 8) | Used Edit instead |
| Implement | `tsc` / tests failed on login tests | Tests filled form before `/me` resolved | Added `await` to `fillLogin(` (via `sed`) |
| Implement | Countdown test failed | 1-second timer scheduled before fake timers were enabled | Switched to fake timers from test start |
| Implement | Select placeholder matched error text, so queries were ambiguous | Duplicate text | Renamed placeholder to "Select…" |
| Implement | Lint rule violation on `formatCountdown` | Helper defined in a component file | Moved to `lib/format.ts` |
| Implement | Focus return after modal close was unreliable | Focus set before unmount | Moved focus restore into an effect after unmount |
| Test | `cd backend` failed (exit 1) | Shell working directory was still `frontend/` | Re-ran with `cd ../backend` |
| Test | `docs/BUILD_PLAN.md` path not found | Same working-directory problem | Used the correct relative path |

## 8. Permission denials and tooling problems

- **Implement:** `Bash` heredoc appending to `frontend/src/styles/app.css` was denied. The action was not performed; Edit was used.
- **Implement:** `Bash` `git -C .. status --short` was denied. The changed-file list therefore came from the diff stats, not a live `git status`.
- **Test:** no denials. Working-directory confusion caused two failed commands (section 7).
- **Tooling gap:** the repo has no E2E framework, so the browser flow could not be run.

## 9. AI assistance

| Prompt | Use | How output was checked or changed |
|---|---|---|
| [01-readiness.prompt.md](../../build-logs/phase-08/01-readiness.prompt.md) | Readiness check of the design against the admin screens | Findings and decisions D1–D5 adopted in implement step. Not separately verified against the spec in this log. |
| [02-implement.prompt.md](../../build-logs/phase-08/02-implement.prompt.md) | Build backend gaps and the admin frontend | Checked by the full test, lint, type and build run. Test-failure fixes listed in section 7. Output was not run against a real backend. |
| [03-test.prompt.md](../../build-logs/phase-08/03-test.prompt.md) | Run suites and report coverage | Counts taken from run output. The test step made no file changes. |

## 10. Outstanding issues and follow-ups

1. **No browser E2E.** The add → customer menu → disable → delete flow needs a real backend with a seeded manager account and a browser test framework.
2. **Logged-out direct-URL check** for each `/admin/*` page is not run in a browser. Only the login redirect is covered, by a component test.
3. **One backend test skipped** and not investigated.
4. **Discrepancy in `docs/BUILD_PLAN.md`.** The implement report says Phase 8 was ticked and Open question 23 added. The test report says Phase 8 was left unticked. The test step made no file changes, so the implement-step state stands. The Phase 8 checklist items currently read `[x]`. Confirm the intended status before the stage two report.
5. **Manual check:** the 429 countdown and the session-expiry redirect have only been checked with mocks.
6. **Doc change:** `docs/ui-design.md` §7.3 now differs (required fields, D6). Confirm the design doc is the one to update.
