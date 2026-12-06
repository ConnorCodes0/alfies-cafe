# Phase 9 NFR results

Run 2026-12-06 (test attempt 1) on a Windows 11 laptop: Postgres 16 in Docker, one uvicorn worker (no reload), fake payment provider, stub POS. Results are indicative, not a production guarantee (see Phase 10).

| NFR | Priority | Method | Threshold | Measured result | Pass/fail | Evidence |
|---|---|---|---|---|---|---|
| 1 | Must | Locust, 50 users, 5 min, full order flow | 0 failures, p95 < 3 s | 23,685 requests, 0 failures, p95 280 ms, max 716 ms | Pass | `build-logs/phase-09/locust-test1_stats.csv` |
| 2 | Must | Same run, then `tests/nfr/check_integrity.py` and an order count; concurrent same-basket test | No lost/duplicated orders, correct totals/items | 1,736 checkouts = 1,736 new orders = 1,736 approved payments; 0 integrity violations (totals = item lines, one approved payment per order, payment = total, basket totals, no duplicate lines, no unpaid order sent to POS); concurrent basket test passes | Pass | `check_integrity.py` output; `test_phase9_nfr.py` |
| 3 | Should | Playwright, Slow 4G + 4x CPU, cold cache | < 3 s | Menu usable 1,987 ms (LCP 1,928 ms) | Pass | `tests/nfr/e2e/performance.spec.ts` |
| 4 | Should | Locust, add-to-basket | p95 < 1 s | p95 220 ms (3,451 requests) | Pass | `locust-test1_stats.csv` |
| 5 | Must | Usability test with first-time users | Orders without help | Not run (needs real people) | Not tested | Manual |
| 6 | Must | Playwright at 360 px | Consistent nav, no overflow | Pass | Pass (automated part) | `e2e/responsive.spec.ts` |
| 7 | Must | pytest: admin route sweep, security headers, secret-key guard; pip-audit | All admin routes need auth | 15/15 Phase 9 backend tests pass | Pass | `tests/integration/test_phase9_nfr.py` |
| 8 | Must | pytest fake-provider guard; hosted Stripe Checkout | No raw card data stored | Pass | Pass | backend tests |
| 9 | Must | Integrity check after load; concurrent basket test | 0 violations | 0 violations | Pass | as NFR 2 |
| 10 | Must | Playwright 360/768/1280 px | No sideways scroll, taps ≥ 44 px | Pass | Pass | `e2e/responsive.spec.ts` |
| 11 | Must | Playwright: Chromium, Firefox, WebKit, Pixel 7, iPhone 15 emulation | Core flow passes | 14 passed, 16 skipped by design (perf/responsive run on one engine), 0 failed | Pass (engines); real Safari/Edge manual | `e2e/core-flow.spec.ts` |
| 12 | Must | Privacy page test, retention job test, no-PII log scan | Notice reachable; retention works; no PII logged | Pass | Pass (automated); legal wording needs café review | `e2e/core-flow.spec.ts`, `test_phase9_nfr.py` |

## Other checks

| Check | Result |
|---|---|
| Backend pytest | 396 passed, 1 skipped |
| ruff check | clean |
| Frontend Vitest | 144 passed |
| Frontend lint | clean |
| pip-audit | Only the tool's own `pip 23.2.1` advisory (PYSEC-2026-3721) in the venv; no project dependency findings |

## Note on the database

Two orders (`pending`/`pending`, created 16:44) are left over from earlier runs and were unpaid before this load test started. They are not part of the 1,736 orders from this run. The dev DB now holds about 3,500 synthetic orders.

## Remaining manual checks

1. NFR5: usability test with first-time users (not run, Must).
2. Real iPhone Safari and real Edge (NFR11).
3. Real 4G phone menu load (NFR3).
4. Café to confirm the privacy notice wording and the 12-month retention period (Open question 24).
5. Remove the unused npm `docker` package from `backend/` (27 advisories; deletion was blocked in the automated run).

## Phase 9 sign-off

Not ticked as complete: NFR5 is a Must and has not been tested.
