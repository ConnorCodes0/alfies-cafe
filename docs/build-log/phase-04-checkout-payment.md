# Phase 4: Checkout & payment (build log)

## 1. Overview

- **Goal:** Build checkout: a summary of the basket, placing an order from it, paying through Stripe's hosted checkout page, and handling webhooks, declines and unknown payment results without double charges.
- **Outcome:** Implemented and tested with a fake payment gateway. The one live Stripe test-mode payment (card 4242…) was **not run**: there are no `sk_test_` keys in `backend/.env` and no Stripe CLI on the machine.
- **Final status:** `WARN` for the test step and the implement step. Phase 4 is **not ticked** in `docs/BUILD_PLAN.md` until the live test is run by a human.

## 2. Branch and commits

Branch `feat/phase-4-checkout-payment`, based on `feat/phase-3-admin-auth-menu`.

| Commit | Message |
|---|---|
| `fcb9816` | feat(phase-4): checkout & payment |
| `c024db4` | test(phase-4): verify checkout & payment |

The readiness step made no commit.

## 3. Readiness findings

Readiness status: `WARN`. No blockers.

| Type | Finding |
|---|---|
| Gap | `services/orders.py` was an empty stub and `integrations/payment/` was empty. Both had to be built. |
| Gap | No migration needed: `provider_reference` holds the Stripe Checkout Session ID. |
| Warning | No Stripe test keys in `backend/.env`, so no real test-mode payment could run. |
| Warning | Stripe CLI not installed, so local webhook forwarding was unavailable. |
| Warning | Open question 2 (PayPal / Apple Pay / Google Pay) was not recorded in the build plan. |
| Warning | Diagram 11 (order payment states) did not exist; diagram 06 needed `PaymentGateway` and `verifyPayment`. |
| Warning | Confirmation and "POS pending" screens exist only as API states until Phase 7. |

## 4. Decisions made

**All decisions in this phase were made by the agent without a human, because the run was unattended.** Items marked **[flagged]** were recorded in the step reports as auto-decided and need review.

| # | Decision | Step | Flag |
|---|---|---|---|
| D1 | Use a Stripe Checkout Session (hosted page), not Payment Element + PaymentIntent. Recorded as Open question 17. | Readiness, implement | **[flagged]** |
| D2 | Open question 2: card, Apple Pay and Google Pay in scope; PayPal deferred (dashboard switch, untested). | Readiness, implement | **[flagged]** |
| D3 | No migration: `provider_reference` stores the Checkout Session ID. | Readiness | |
| D4 | At most one open payable Session per customer session. Retry after decline adds a new payment row on the same order. Retry blocked while unresolved. | Readiness | |
| D5 | Webhook duplicates handled by a row lock plus forward-only status changes; no event table. | Readiness | |
| D6 | Basket is cleared only when payment is approved. | Readiness | |
| D7 | Customer details are not sent to Stripe (NFR12). Added `PUBLIC_APP_URL`; live keys refused outside production. | Readiness, implement | |
| D8 | Checkout session lasts 31 minutes (Stripe's minimum is 30). Added `CHECKOUT_SESSION_MINUTES`. | Implement | |
| D9 | Phone must match `+?[0-9 ()-]{6,30}`; notes limited to 500 characters. | Implement | **[flagged]** (not in the log's flagged list) |
| D10 | Checkout summary returns 200 with `can_checkout=false` and `problems` for unavailable items; only an empty basket returns 409. | Implement | |
| D11 | Retry after decline re-checks that the order's items are still available. | Implement | |
| D12 | Before a new checkout or retry, an open earlier attempt is closed at Stripe. If it was already paid, return 409 `order_already_paid`. | Implement | |
| D13 | If Stripe is unreachable when checkout starts, nothing is created (503 `payment_unavailable`). | Implement | |
| D14 | Added `DomainError.extra()` so error bodies can carry `problems`, `fields` or `order_id`, never personal data. | Implement | |
| D15 | POS hook is a no-op `DeferredPOSService`; Phase 5 swaps it in through `get_pos_service`. | Implement | |
| D16 | Test step: added 3 tests for diagram 11 branches that had none. Marked the run `WARN`, not `BLOCKED`, because only the live Stripe check needs a human. Added the test results and the steps to finish to the BUILD_PLAN Phase 4 notes. | Test | **[flagged]** |

## 5. What was implemented

| Module | What it does |
|---|---|
| `schemas/checkout.py` | Request and response models for checkout, orders and payments. |
| `services/basket_checkout.py` | Checkout summary; empty-basket refusal; availability re-check. |
| `services/orders.py` | Order creation (price snapshot into order lines), payment attempts, webhook handling, provider verification, reconciliation helper (`reconcile_unresolved`). |
| `services/errors.py` | Domain error types, including `extra()` for safe error details. |
| `integrations/payment/base.py` | `PaymentGateway` interface and result types. |
| `integrations/payment/stripe_gateway.py` | Stripe Checkout Session creation, lookup, expiry and webhook signature check. |
| `integrations/payment/fake.py` | `FakePaymentGateway` used by the tests. |
| `integrations/pos/base.py` | `POSService` interface; `submit_paid_order` hook. |
| `api/checkout.py`, `api/orders.py`, `api/payments.py` | Thin HTTP routes: `GET /api/checkout/summary`, order create and read, payment retry, `POST /api/payments/webhook`. |
| `api/deps.py`, `api/errors.py` | Dependency wiring (`get_pos_service`, payment gateway) and error handler. |
| `core/config.py`, `.env.example` | Stripe, `PUBLIC_APP_URL` and `CHECKOUT_SESSION_MINUTES` settings. |
| `data/repositories/order_repository.py`, `basket_repository.py` | Order and payment queries; basket lookup with row lock. |
| `docs/diagrams/11-order-payment-states.mmd` | New state diagram (renders with mermaid-cli). |
| `docs/diagrams/06-class-diagram.mmd` | Added `PaymentGateway` and `verifyPayment`. |

## 6. Testing

**Ran:**

- Full backend suite at implement: 311 passed, 1 skipped; `ruff check` and `ruff format` clean.
- Full backend suite at test: 314 passed, 1 skipped (3 tests added, see D16).
- Frontend: 1 passed.
- NFR8 search across code, `build-logs/*.md` and backend log files for card-number patterns: no card data found (only lock-file hashes, the test prompt and docs).

**Requirement → test → result**

| Requirement | Test(s) | Result |
|---|---|---|
| FR14 empty basket cannot check out | `test_fr14_empty_basket_cannot_checkout`, `test_fr14_summary_blocks_empty_basket`, `test_diagram03_deleted_item_removed_then_empty_basket_refused` | Pass |
| FR15 summary totals | `test_fr15_summary_returns_items_quantities_prices_and_total`, `test_fr15_summary_flags_item_that_became_unavailable`, `test_fr15_create_order_snapshots_unit_prices` | Pass |
| FR16 notes saved on order | `test_fr16_notes_and_details_saved_on_order`, `test_fr16_notes_too_long_rejected` | Pass |
| Customer details (name/email required, phone optional) | `test_client_q1_name_and_email_required`, `test_client_q1_missing_fields_are_validation_errors`, `test_client_q1_phone_optional_but_checked` | Pass |
| Unavailable item blocked before payment | `test_diagram03_availability_rechecked_just_before_payment`, `test_retry_rechecks_items_still_available` | Pass |
| FR17 approved → paid, basket cleared | `test_fr17_webhook_approved_marks_order_paid_and_clears_basket` | Pass |
| UC-10 declined keeps basket, retry adds row | `test_uc10_declined_payment_keeps_basket_and_allows_retry` (2 cases) | Pass |
| Unknown status → provider checked | `test_customer_return_verifies_with_provider_when_webhook_is_late`, `test_diagram11_unknown_status_calls_verify_with_provider` (new) | Pass |
| Still unknown → unresolved, never recharged | `test_unknown_status_becomes_unresolved_and_is_never_recharged`, `test_closing_previous_attempt_with_provider_down_blocks_new_checkout` | Pass |
| Bad or missing webhook signature rejected | `test_webhook_rejects_bad_or_missing_signature` | Pass |
| NFR9 duplicate / out-of-order webhooks | `test_nfr9_duplicate_webhook_is_idempotent`, `test_nfr9_out_of_order_webhook_never_moves_paid_back` | Pass |
| NFR8 no card data stored or logged | `test_nfr8_payment_row_holds_no_card_data`, `test_nfr8_live_stripe_keys_refused_outside_production` | Pass |
| Diagram 11: check says declined → declined | `test_diagram11_verify_says_declined_keeps_basket_and_allows_retry` (new) | Pass |
| Diagram 11: unresolved → declined by reconciliation | `test_diagram11_unresolved_payment_reconciled_to_declined` (new) | Pass |
| Live Stripe test-mode checkout (4242…) | `test_fr17_live_stripe_test_mode_checkout_session` | **Skipped**: no test key |

## 7. Errors and fixes

| Step | Command or test | Symptom | Cause | Fix |
|---|---|---|---|---|
| Readiness | `stripe listen` (checked by the agent) | `stripe: command not found` (exit 127) | Stripe CLI not installed | None. Recorded as a warning; webhooks tested with signed payloads instead. |
| Implement | `ruff check` after `import app.main` | E501 line too long (101 > 100) at `stripe_gateway.py:51` | Function signature too long | Edited the signature; re-ran `ruff format` and `ruff check`, both clean. |
| Implement | `mmdc -i … -o …` | `mmdc: command not found` (exit 127) | mermaid-cli not installed globally | Ran it through `npx -y @mermaid-js/mermaid-cli`; both diagrams rendered. Scratch SVGs deleted. |
| Test | Grep on `backend/tests/integration` | Path does not exist | Working directory was `backend/`, so the relative path was wrong | Re-ran the search with the `def test_` pattern. No effect on the code. |
| Test | Live Stripe test | Skipped, not failed | No `sk_test_` key and no Stripe CLI | Not fixed; needs a human (see §10). |

No failing tests were recorded at any point in the phase.

## 8. Permission denials / tooling problems

- **Denied:** `Bash: git -C .. status --short` (implement step). The changed-file list in the implement report was compiled by hand. The `git show --stat` output in §2 and the `git log --stat` in the run log are the authoritative lists.
- **Missing tools:** Stripe CLI (not installed); `mmdc` (not on PATH, worked around with `npx`).
- **Environment:** No Stripe test keys in `backend/.env`.

## 9. AI assistance

| Step | Prompt | How the output was checked or changed |
|---|---|---|
| Readiness | [01-readiness.prompt.md](../../build-logs/phase-04/01-readiness.prompt.md) | Report reviewed in the run log. Recommended Checkout Session and idempotency plan were followed in implement. |
| Implement | [02-implement.prompt.md](../../build-logs/phase-04/02-implement.prompt.md) | Output checked by full pytest run (311 passed, 1 skipped), ruff check and format, and mermaid render of diagrams 06 and 11. One ruff E501 fix made. |
| Test | [03-test.prompt.md](../../build-logs/phase-04/03-test.prompt.md) | Three diagram 11 tests added by the agent; suite re-run (314 passed, 1 skipped). Build plan notes written by the agent. |
| Summary | [04-summary.prompt.md](../../build-logs/phase-04/04-summary.prompt.md) | This document. Written from the run log, step reports, and git history; the action logs were searched only for errors. |

## 10. Outstanding issues and follow-ups

1. **Run the live Stripe test-mode check.** Add `sk_test_` and `pk_test_` keys to `backend/.env`, install the Stripe CLI, run `stripe listen --forward-to localhost:8000/api/payments/webhook`, then run `test_fr17_live_stripe_test_mode_checkout_session` and pay one hosted checkout with 4242 4242 4242 4242.
2. **Tick Phase 4** in `docs/BUILD_PLAN.md` once item 1 passes.
3. **Review flagged decisions** D1, D2, D9 and D16.
4. **Phase 5:** `reconcile_unresolved` has no scheduler yet. Also replace `DeferredPOSService` with a real POS submission.
5. **Phase 7:** confirmation and "POS pending" screens are API-only until the frontend exists. The Phase 7 "Stripe payment element" bullet should change to "redirect to Stripe Checkout" (per the readiness report).
6. **Open question 2 (PayPal)** is deferred and untested.
