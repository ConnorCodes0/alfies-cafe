# Phase 9: Non-functional testing & hardening (build log)

## 1. Overview

- **Goal:** Test the non-functional requirements (NFR1–NFR12) with load, performance, browser, viewport, security and data-protection checks, and fix what the tests find.
- **Outcome:** All automated Phase 9 checks pass. Two steps finished with status WARN. Phase 9 is **not ticked** in `docs/BUILD_PLAN.md` because NFR5 (usability with real people, a Must) has not been tested.
- **Final status:** WARN (implement: WARN, test: WARN, readiness: PASS).
- **Caveat:** All performance numbers come from a laptop running Postgres in Docker with fake payment and POS providers. They are indicative only.

## 2. Branch and commits

Branch `test/phase-9-nfr-hardening`, based on `feat/phase-8-admin-frontend`.

| Commit | Message |
|---|---|
| `d2e6622` | test(phase-9): non-functional testing & hardening |
| `09e2d8a` | test(phase-9): verify non-functional testing & hardening |

The readiness step made no commit. The implement step changed 36 files (+1445 / −17). The test step added `docs/nfr-results.md` (+44).

## 3. Readiness findings

The readiness step (PASS) found no blockers. Gaps in the codebase:

- No load, browser or Lighthouse tooling installed.
- No privacy notice in `frontend/src`.
- No data retention job (`jobs/` had only reconcile and scheduler).
- No security headers (only CORS).
- The login rate limiter is in-process, so it is per worker and resets on restart.
- Earlier phases had deferred two items to this phase: the two-connection concurrent basket test and the contrast-ratio check on `ui-design.md` §2.
- Manual-only checks: NFR5 usability, real Safari/iPhone and Edge (NFR11), real 4G (NFR3), privacy-notice legal wording (NFR12), production HTTPS (Phase 10).

Full plan: [01-readiness.prompt.md](../../build-logs/phase-09/01-readiness.prompt.md) and [01-readiness.md](../../build-logs/phase-09/01-readiness.md).

## 4. Decisions made

Decisions marked **(review)** were made without a human and need checking.

| # | Decision | Source |
|---|---|---|
| 1 | **(review)** Customer details are anonymised after 12 months by a daily job, with no schema change. The café must confirm the period (Open question 24). | readiness, implement |
| 2 | **(review)** Tools: Locust for load, Playwright for browsers. Lighthouse CLI was not used; a Playwright throttle matches Lighthouse's Slow 4G profile instead (Open question 25). | readiness, implement |
| 3 | **(review)** New `PAYMENT_PROVIDER=stripe\|fake` setting so a running server can use fake payments. Refused in production. | implement |
| 4 | **(review)** Production runs one uvicorn worker. This keeps the in-process login limiter correct and met the targets with margin. | implement |
| 5 | **(review)** Security headers added. HSTS is sent only when `HSTS_ENABLED=true`. A production check refuses a placeholder or short `SECRET_KEY`. | readiness, implement |
| 6 | **(review)** A privacy page was added, linked from checkout. Its wording needs café sign-off. | readiness, implement |
| 7 | **(review)** A strong `secret_key` was added to one production `Settings` call in `test_phase4_payments.py` so it passes the new production check. Nothing was weakened. | implement |
| 8 | Load test re-run fresh in the test step (CSV `locust-test1`) rather than reusing the implement-step numbers. | test |
| 9 | Phase 9 left unticked in `BUILD_PLAN.md` because NFR5 is untested. | test |
| 10 | Header café-name link given a larger tap target in `app.css` (it was 27 px tall, under the 44 px rule). | implement |
| 11 | `npm audit fix` run on the frontend, which updated `frontend/package-lock.json`. | implement |

## 5. What was implemented

| Area | File(s) | What it does |
|---|---|---|
| Security headers | `backend/app/core/security_headers.py`, `backend/app/main.py` | Middleware adds nosniff, frame-deny, referrer-policy and HSTS (when enabled). |
| Config | `backend/app/core/config.py`, `backend/.env.example` | New settings, production secret-key check, payment provider switch. |
| Payment switch | `backend/app/api/deps.py` | Chooses Stripe or fake payments from `PAYMENT_PROVIDER`. |
| Retention | `backend/app/jobs/retention.py`, `backend/app/jobs/scheduler.py`, `backend/app/data/repositories/order_repository.py`, `backend/app/models/order.py` | Daily job anonymises customer name and email after 12 months. |
| Backend tests | `backend/tests/integration/test_phase9_nfr.py` (315 lines) | Phase 9 pytest checks (15 tests). |
| Privacy page | `frontend/src/pages/PrivacyPage.tsx` (+ test), `routes.tsx`, `CheckoutPage.tsx` | Privacy notice, routed and linked from checkout. |
| Layout fix | `frontend/src/styles/app.css`, `frontend/vite.config.ts` | Tap-target fix; preview proxy. |
| NFR test suite | `tests/nfr/` | Locust file (`locustfile.py`), DB integrity script (`check_integrity.py`), Playwright config and specs (`core-flow`, `responsive`, `performance`), own `package.json`, `tsconfig.json`, README. |
| CI | `.github/workflows/ci.yml` | Runs pip-audit, and a frontend job (lint, tests, build, `npm audit --omit=dev`). |
| Docs | `docs/BUILD_PLAN.md`, `docs/stage-two-implementation-report.md`, `docs/nfr-results.md` | Phase 9 notes and results. |

## 6. Testing

**What ran (final test step, against the implement-step build):**

- Backend: 396 passed, 1 skipped; ruff clean.
- Frontend: 144 passed; lint clean.
- Load test: Locust, 50 users, 5 min, uvicorn with 1 worker.
- Integrity check: `check_integrity.py`.
- Playwright: 14 tests across 5 projects (Chromium, Firefox, WebKit, Pixel 7, iPhone 15 emulation), 0 failed.
- Audits: pip-audit, npm audit (frontend, `tests/nfr`, `backend`).

**Requirement → test → result:**

| NFR | Test (by file/topic) | Result (test step) |
|---|---|---|
| 1 | `tests/nfr/locustfile.py`, 50 users × 5 min | 23,685 requests, 0 failures, p95 280 ms: Pass |
| 2 | `check_integrity.py` + concurrent-basket test | 1,736 checkouts = 1,736 orders = 1,736 approved payments; 0 violations: Pass |
| 3 | `performance.spec.ts` (Slow 4G, 4× CPU) | Menu 1.99 s (implement: 1.9–2.6 s): Pass |
| 4 | Locust add-to-basket percentiles | p95 220 ms: Pass |
| 5 | Usability with first-time users | **Not run** |
| 6, 10 | `responsive.spec.ts` at 360/768/1280 | No sideways scroll; taps ≥ 44 px: Pass |
| 7, 8, 9, 12 | `test_phase9_nfr.py` | 15 passed: Pass |
| 11 | `core-flow.spec.ts` on 5 projects | 14 passed: Pass (real Safari and Edge still manual) |

**Implement-step numbers (for comparison):** 23,559 requests, p95 300 ms (Locust); add-to-basket p95 230 ms; 1,756 orders, 0 violations.

## 7. Errors and fixes

| Step | Symptom | Cause | Fix |
|---|---|---|---|
| Readiness | ripgrep rejected a glob (`nested alternate groups are not allowed`) | Nested `{}` in the glob | Step continued with simpler searches. |
| Implement | `Path does not exist: backend/app/models` | Working directory was `backend/` | Used the correct path. |
| Implement | Core-flow Playwright test failed on `getByRole('button', { name: 'Checkout' })` | Checkout is a link when enabled | Selector changed to `link` in `core-flow.spec.ts` and `responsive.spec.ts`. |
| Implement | Header brand link 27 px tall, failing the 44 px tap target (NFR10) | CSS | Tap-target fix in `app.css`. |
| Implement | Chromium lost the response body when the page redirected | Playwright redirect behaviour | Response captured via route interception. |
| Test | `cd frontend` failed (exit 1) | Wrong working directory | Re-ran with `cd ../frontend`. |
| Test | `npm run preview` failed: port 4173 already in use | Another preview server was running | Playwright ran against the existing server. The served build was **not** confirmed. |

## 8. Permission denials / tooling problems

Denied in the implement step (per RUN_LOG):

- `rm package.json package-lock.json && rm -rf node_modules && ls` in `backend/`. The unused npm `docker` package was **not** removed.
- A `sed` edit to the Playwright specs (the Edit tool was used instead).
- Several combined `npm audit` / `cd` / log-scan commands (split into separate calls).
- `git check-ignore` and a `ruff format`/`ruff check` call were also denied. Other tools covered them.

The test step had no denials. Other tooling problems were the `cd` error and the port conflict above.

## 9. AI assistance

| Prompt | Note on checking or changes |
|---|---|
| [01-readiness.prompt.md](../../build-logs/phase-09/01-readiness.prompt.md) | Produced the NFR1–12 test plan. Its gap findings were used by the implement step. |
| [02-implement.prompt.md](../../build-logs/phase-09/02-implement.prompt.md) | Built the tests, hardening and privacy page. Its outputs were checked by running the test suites; the selector, CSS and audit fixes above were made during this step. |
| [03-test.prompt.md](../../build-logs/phase-09/03-test.prompt.md) | Re-ran the load test, integrity check and browser tests and wrote `docs/nfr-results.md`. Re-ran rather than trusting implement-step numbers. |
| [04-summary.prompt.md](../../build-logs/phase-09/04-summary.prompt.md) | Wrote this log from the RUN_LOG and phase reports. |

## 10. Outstanding issues and follow-ups

1. **NFR5 (Must):** usability test with 3–5 first-time users has not been run. Phase 9 stays unticked until it is.
2. **Manual checks:** real iPhone Safari, real Edge, real 4G phone (NFR3, NFR11).
3. **Café sign-off:** privacy-notice wording and the 12-month retention period (Open questions 24 and 25).
4. **Unused npm `docker` package** in `backend/package.json` and `package-lock.json`: 27 advisories (5 critical). Deletion was denied, so a human must remove it.
5. **pip-audit:** reports an advisory on pip 23.2.1 itself (tooling, not a project dependency).
6. **Dev database:** load tests left about 1,750–3,500 synthetic orders (figures differ between the two steps). Two unpaid orders from before the load test remain. Clean up or reseed before relying on the dev DB.
7. **Preview server:** the Playwright run used a pre-existing server on port 4173, so the served build was not verified.
8. **Login rate limiter:** in-process only. Production is pinned to one worker; a shared store is needed for multiple workers.
9. **Seed file:** a random `SEED_MANAGER_PASSWORD` was added to the git-ignored `backend/.env` so seeding could run. It is not tracked.
10. **Results caveat:** all numbers are from a laptop with fake payment and POS providers.
