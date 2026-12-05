# Phase 5: POS integration & notifications - build log

Sources: `build-logs/RUN_LOG.md` (Phase 5 section), the step reports in `build-logs/phase-05/` (`01-readiness.md`, `02-implement.md`, `03-test.md`), the action logs for error lookup, and `git log --stat feat/phase-4-checkout-payment..HEAD`.

## 1. Overview

- **Goal:** connect paid orders to the café's POS (FR20, UC-15) and send a receipt email (Client Q9), without losing a paid order when the POS or email fails (NFR9).
- **Outcome:** built against a stub POS and a console/SMTP email sender. The real POS adapter is not built because the café's POS vendor and API are unknown (Open question 5).
- **Final status:** **WARN**. The last step (test) returned WARN. The phase is ticked in `docs/BUILD_PLAN.md` against the stub POS only.
- **Timing:** started 2026-12-05 19:34:21; finished 19:48:52 (last step). Steps: readiness 0m45s, implement 11m10s, test 2m33s. Turns 23 / 139 / 27. Cost $0.22 / $3.96 / $0.34 (total $4.52).

## 2. Branch and commits

Branch `feat/phase-5-pos-notifications`, based on `feat/phase-4-checkout-payment`.

| Step | Hash | Message |
|---|---|---|
| 01 readiness | none | (no file changes) |
| 02 implement | `997dc3e` | `feat(phase-5): pos integration & notifications` |
| 03 test | `eb97f36` | `test(phase-5): verify pos integration & notifications` |

Diff from Phase 4: 36 files changed, 2218 insertions, 48 deletions (across the two commits).

## 3. Readiness findings

Readiness returned **PASS** with no blockers. Findings:

- **POS vendor unknown** (Open question 5). Only Client Q12 is known. The real adapter can't be built yet.
- **Open question 7** (amend/cancel updates from the POS) unresolved. Recommended one-way updates for now.
- **Production email provider and domain** deferred to Phase 10.
- **Design gap:** `_mark_paid` called the POS inside the payment transaction. It had to move to after the commit so a slow POS can't hold locks or roll back a paid order.
- **Phase 4 gap:** the Stripe test-mode end-to-end payment still hadn't run (no `sk_test_` key).

## 4. Decisions made

All decisions below were **auto-decided by the orchestrator** (recorded in `docs/BUILD_PLAN.md` Open questions 5, 6, 7 and 18, marked "auto-decided by orchestrator, review"). **Please review each one.**

| # | Decision | Source |
|---|---|---|
| D1 | POS delivery via a `POSService` interface with a `POSClient` adapter. `StubPOSService` is selected by `POS_PROVIDER=stub` (default). `FakePOSService` is for tests. `DeferredPOSService` is kept for `POS_PROVIDER=none`. | Readiness, implement |
| D2 | POS payload keyed by `order_id` (idempotency key `alfies-order-{id}`). Includes the customer name; excludes email and phone (NFR12). | Readiness, implement |
| D3 | Timeout or outage leaves `pos_status=pending`. Rejection or reaching the max attempts sets `failed`. A stale `sent` is treated as `pending`. | Readiness |
| D4 | Retry and reconciliation use APScheduler in the FastAPI lifespan, with Postgres as the state store. Celery and RQ rejected. | Readiness, implement |
| D5 | Automatic retry covers `pending` and `failed` orders while attempts remain, plus `sent` orders older than 120 s. Backoff is 30 s × 2^(n-1), capped at 1800 s. Max 10 attempts. Manual admin retry ignores backoff and the limit. | Implement |
| D6 | Receipts use SMTP behind an `EmailService` interface. Mailpit is an opt-in docker-compose profile. Dev default `EMAIL_PROVIDER=console`. Receipt is sent only after POS confirms, at most once (`receipt_sent_at`). | Readiness, implement |
| D7 | Open question 7: updates are one-way. The POS is the source of truth after it confirms an order. | Readiness, implement |
| D8 | New permissions `orders.view` and `orders.retry`, allowed for both roles. Admin responses omit customer details. | Implement |
| D9 | The Phase 3 admin-route test was extended to cover the three new routes. Nothing was removed. (Not a design decision, but a test change made by the implement step.) | Implement |
| D10 | Test step added two gap tests (see §6) and ticked Phase 5 on the stub POS, leaving the real-adapter task and Open question 5 unticked. | Test |

## 5. What was implemented

Paths are under `backend/` unless shown otherwise.

| Area | File(s) | What it does |
|---|---|---|
| POS | `app/integrations/pos/base.py`, `__init__.py` | `POSService` and `POSClient` interfaces, POS error types (`POSUnavailableError`, `POSTimeoutError`, `POSRejectedError`) |
| POS | `app/integrations/pos/stub.py` | Stub POS client; can be set to fail or time out (used by tests and dev) |
| POS | `app/integrations/pos/fake.py` | Fake POS for tests |
| Email | `app/integrations/email/{base,smtp,fake,__init__}.py` | Email interface, SMTP sender, fake sender |
| Factory | `app/integrations/factory.py` | Chooses the POS and email implementations from settings |
| Services | `app/services/pos_delivery.py` | Submits paid orders to the POS after commit; updates `pos_*` columns; never raises for POS errors |
| Services | `app/services/notifications.py` | Receipt email, sent once after confirmation; logs without the email address |
| Services | `app/services/orders.py`, `errors.py` | `_mark_paid` now hands off after commit; new error types |
| Jobs | `app/jobs/reconcile.py`, `scheduler.py`, `__init__.py` | Retry and reconciliation job (every 60 s in the API process; also runnable with `python -m app.jobs.reconcile`). Locks rows with `FOR UPDATE SKIP LOCKED`. Re-checks unresolved payments and resends failed receipts |
| Data | `app/data/repositories/order_repository.py` | Lists orders awaiting POS, with backoff |
| Models | `app/models/enums.py` | Three added lines (new enum values; exact values not recorded in the logs) |
| API | `app/api/admin_orders.py`, `app/schemas/admin_orders.py` | Admin routes: list undelivered orders, manual POS retry for one order, reconciliation report |
| API | `app/api/deps.py`, `app/api/errors.py`, `app/schemas/checkout.py`, `app/main.py` | Dependency wiring, error mapping, schema update, scheduler startup in the lifespan |
| Config | `app/core/config.py`, `backend/.env.example`, `backend/requirements.txt`, `backend/requirements.lock`, `docker-compose.yml` | New settings (`POS_*`, `SCHEDULER_ENABLED`, `SMTP_*`, `EMAIL_*`), APScheduler dependency, Mailpit service |
| Diagrams | `docs/diagrams/06-class-diagram.mmd`, `08-sequence-checkout-payment-pos.mmd` | Updated to match the design (POS after commit) |
| Tests | `tests/integration/test_phase5_pos.py` (29 tests), `test_phase5_receipts.py` (11 tests), `conftest.py`, `test_phase3_admin.py` | See §6 |

Behaviour: a paid order reaches the POS after the payment commit. A POS outage keeps the paid order as `pending`, and the customer sees "Payment succeeded, POS processing pending." A retry after a lost POS acknowledgement creates only one POS order.

## 6. Testing

**Ran:**

| Step | Command / suite | Result |
|---|---|---|
| Implement | Full backend suite; `ruff check` and `ruff format` | 363 passed, 1 skipped; ruff clean |
| Test | Two new gap tests (`-k "run_twice or max_retries_flags"`) | Passed |
| Test | Frontend `npm test` | 1 of 1 passed |
| Test | Full backend suite | 365 passed, 1 skipped (the live Stripe test, which needs an `sk_test_` key) |
| Test | `ruff check` and `ruff format --check` | Clean |

Diagram branches were checked by reading, not rendered (`mmdc` not installed).

**Gap tests added in the test step:**
- `test_nfr9_retry_job_run_twice_with_recovered_stub_pos_sends_once`: the retry job run twice after the stub recovers sends the order once and one receipt.
- `test_nfr9_max_retries_flags_order_on_reconciliation_report`: an order that used up its retries is flagged on the job report and the admin endpoint.

**Requirement → test → result** (from the test step report):

| Requirement | Test(s) | Result |
|---|---|---|
| FR20: unpaid or declined order never sent to POS | `test_fr20_unpaid_order_is_never_sent_to_pos`, `test_fr20_declined_payment_never_reaches_pos`, `test_fr20_admin_retry_refuses_unpaid_order` | Pass |
| FR20: paid order sent once, with table number and notes | `test_fr20_paid_order_sent_to_pos_with_table_items_and_notes`, `test_nfr9_duplicate_webhook_sends_order_to_pos_once`, `test_fr20_stub_pos_is_idempotent_on_order_reference` | Pass |
| POS confirms → `pos_status=confirmed`, one receipt | `test_client_q9_receipt_sent_once_pos_confirms`, `test_client_q9_receipt_never_sent_twice`, `test_fr20_confirmed_order_shows_confirmed_message` | Pass |
| POS fails or times out → order kept, "pending", no receipt | `test_fr20_pos_error_keeps_paid_order_and_tells_customer_pending`, `test_client_q9_no_receipt_while_pos_pending`, `test_nfr9_unexpected_pos_adapter_error_does_not_lose_paid_order` | Pass |
| Retry job delivers after stub recovers; running twice doesn't double-send | `test_nfr9_retry_job_delivers_order_after_pos_outage`, `test_nfr9_retry_job_run_twice_with_recovered_stub_pos_sends_once` (new), `test_nfr9_retry_after_lost_acknowledgement_creates_no_duplicate_pos_order`, `test_nfr9_confirmed_orders_are_not_retried` | Pass |
| Max retries → order flagged on reconciliation report | `test_nfr9_max_attempts_marks_failed_and_stops_retrying`, `test_nfr9_max_retries_flags_order_on_reconciliation_report` (new) | Pass |
| Reconciliation endpoint needs admin login | `test_nfr7_pos_admin_routes_need_login`, Phase 3 every-admin-route-returns-403 test (new routes included), `test_uc15_admin_reconciliation_report` | Pass |

**Diagram branches:** the test step reports that every POS and receipt branch of diagrams 03 and 08 has a test (for example, "08 Payment status unknown → verified approved → POS" is covered by `test_nfr9_job_reconciles_unresolved_payment_then_sends_to_pos`).

## 7. Errors and fixes

| Step | Symptom | Cause | Fix |
|---|---|---|---|
| Readiness | `ERROR: Path does not exist: docs/diagrams/08-checkout-payment-pos-sequence.mmd` | Wrong file name guessed | Used the real file, `08-sequence-checkout-payment-pos.mmd` |
| Implement | Read of `.env.example` at repo root failed | Working directory was `backend/` | Read `backend/.env.example` instead |
| Implement | A `sed -i` edit to `test_phase3_admin.py` was denied by the permission system | Permission denial (see §8) | Same change made with Edit |
| Test | `.venv/Scripts/ruff check` failed, exit 127 (`No such file or directory`) | Inferred: the shell was still in `frontend/` after the earlier `cd ../frontend` step, so the backend venv path was wrong | Re-ran from `backend/`; ruff check and format passed |

No test failure was recorded in the test step. During implement, the existing Phase 3 admin-route test (every admin route returns 403) failed on the three new routes; the fix was to add those routes to its list. The implement step also reported a backend test run with a passing result; no failing test is recorded in the logs.

## 8. Permission denials and tooling problems

- **Implement:** two shell commands were denied because no approval surface exists in the unattended run:
  1. An in-place `sed` edit of `tests/integration/test_phase3_admin.py` combined with `&&` and `grep`.
  2. A combined `cd .. && ls -a | head -40 && grep ...` command for locating env files.

  Both changes were done with Edit, Glob and Read instead.
- **Readiness and Test:** no permission denials.
- **Tooling:** `mmdc` is not installed, so the edited diagrams 06 and 08 were not render-checked.
- **Dependency:** APScheduler 3.11.3 (and tzlocal) was installed into `backend/.venv` and added to `requirements.txt` and `requirements.lock` by hand, not through a lockfile tool.

## 9. AI assistance

| Step | Prompt | Output | How it was checked or changed |
|---|---|---|---|
| Readiness | [`01-readiness.prompt.md`](../../build-logs/phase-05/01-readiness.prompt.md) | Readiness report, STATUS PASS | Status and decisions recorded in RUN_LOG and BUILD_PLAN; the auto-decided design choices are listed in §4 for review |
| Implement | [`02-implement.prompt.md`](../../build-logs/phase-05/02-implement.prompt.md) | Code, migrations and tests; commit `997dc3e`; STATUS WARN | Tests (363 passed, 1 skipped) and ruff were run by the step; the step's permission denials and hand-edited dependency files are listed in §8 |
| Test | [`03-test.prompt.md`](../../build-logs/phase-05/03-test.prompt.md) | Requirement and diagram mapping, two gap tests; commit `eb97f36`; STATUS WARN | Full backend suite (365 passed, 1 skipped), frontend (1 of 1) and ruff were re-run; the two gap tests were added by this step |
| Summary | [`04-summary.prompt.md`](../../build-logs/phase-05/04-summary.prompt.md) | This document | Written from the RUN_LOG, step reports, action logs (grepped for ERROR) and git log stat only |

## 10. Outstanding issues and follow-ups

- **Real POS adapter** not built. The café's POS vendor and API are unknown (Open question 5). The "Real POS adapter" task stays open.
- **Open question 7** (amend/cancel from the POS) still unresolved. One-way updates for now (D7).
- **Phase 4 live Stripe test** still skipped. It needs an `sk_test_` key.
- **Email provider and SPF/DKIM** deferred to Phase 10.
- **Diagrams 06 and 08** not render-checked (`mmdc` not installed).
- **APScheduler** installed and added to the requirements files by hand. Re-generate the lockfile with the normal tool when it is available.
- **Admin UI widget** for undelivered orders is Phase 8. The customer confirmation screen is Phase 7. The frontend has only one test so far.
- **Auto-decided items** in §4 (D1–D10) need human review.
