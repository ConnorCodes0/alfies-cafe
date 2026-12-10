# Phase 2 — Customer core: table, menu, basket: build log

A factual record of Phase 2 for the stage two implementation report. Sources: `build-logs/phase-02/` (prompts, reports, action logs, transcripts), the Phase 2 section of `build-logs/RUN_LOG.md`, `build-logs/ALERTS.md`, and `git log --stat feat/phase-1-data-layer..HEAD`. All times are local time on 2026-12-04.

## 1. Overview

| | |
|---|---|
| Goal | Build the customer-facing backend core: start a table session from a QR code (FR1, FR2), browse, search and view menu items (FR3–FR8), and manage a basket with server-side Decimal totals (FR10–FR13), keeping the basket when the connection drops (NFR9, client Q14). |
| Branch | `feat/phase-2-customer-core`, from `feat/phase-1-data-layer` |
| Run | Unattended, driven by `scripts/run_phases.py` (max fix attempts 2, step timeout 90 min, default model). Phase started 15:36:12. |
| Steps | readiness → **PASS** (15:37:50), implement → **PASS** (15:44:21), test → **PASS** (15:46:53) |
| Outcome | 8 HTTP routes under `/api` (sessions, menu, basket, plus the optional FR9 popular items), with service-layer business rules, domain errors and a cookie-based customer session. No migration was needed. 181 pytest tests pass against the Postgres test database (80 of them new in this phase), and `ruff check` and `ruff format --check` are clean. Phase 2 is ticked in `docs/BUILD_PLAN.md`. |
| Final status | **PASS.** Open items remain: the API contract and every decision below were auto-decided and need human review; truly concurrent basket requests aren't tested yet; the dev database is still not seeded. |
| Cost / time (from RUN_LOG) | readiness 1m37s / 23 turns / $0.71; implement 6m30s / 71 turns / $2.16; test 2m31s / 28 turns / $0.87. Total: about 10m38s and $3.74. |

## 2. Branch and commits

`git log feat/phase-1-data-layer..HEAD` (newest first):

| Hash | Message | Files |
|---|---|---|
| `abbf221` | test(phase-2): verify customer core: table, menu, basket | `backend/tests/integration/test_phase2_verification.py` (+229), `docs/BUILD_PLAN.md` (+3/−1) |
| `ed02228` | feat(phase-2): customer core: table, menu, basket | 22 files, +1722/−17 (see §5) |

The readiness step made no commit because it changes no files.

## 3. Readiness findings

Source: `build-logs/phase-02/01-readiness.md`. Status PASS, with **no blockers**. Docker showed both Postgres containers (dev on 5432, test on 5433) up and healthy.

**Phase 1 status:** every model and repository that Phase 2 needs exists: `CafeTable`/`TableRepository`, `CustomerSession`/`SessionRepository`, `Menu` and `MenuItem`/`MenuRepository`, `Basket` and `BasketItem`/`BasketRepository`, plus `RatingRepository.average_for_item`.

**Gaps found (the implement step handled all of them, no human needed):**
- `BasketRepository` couldn't lock the basket row, so a `for_update` option was needed for concurrent changes (NFR2, UNIQUE `(basket_id, item_id)`).
- `CafeTable.validateReference` from diagram 06 isn't on the model. It is a lookup, so it was planned for the service layer.
- `customer_session` has no expiry column. Expiry is worked out from `started_at` + `SESSION_EXPIRY_MINUTES` (180), so no migration was needed.
- `app/services/*.py` were one-line stubs, and `app/schemas/` and `app/api/` only held the health check. This was expected.

**Gaps between the design and the build plan:**
- BUILD_PLAN said `GET /t/{qr_reference}` "returns the session ID". The readiness step proposed `POST /api/sessions` instead (creating state on a GET is unsafe, because link previewers and prefetchers would create sessions, and `/t/:qrRef` is the frontend route). It also proposed that the token is not returned in the body.
- FR9 "popular" can only sort by average rating until Phase 4 creates paid orders.

**Warnings:**
- The dev database is not seeded (`SEED_MANAGER_PASSWORD` is not in `backend/.env`).
- The default `DATABASE_URL` in `config.py` is SQLite. `SELECT … FOR UPDATE` does nothing there, so tests must use the Postgres test database.
- Earlier auto-decided Open questions (1, 3, 4, 9–12, 14) are still unconfirmed. Phase 2 relies on Q1 (categories), Q12 (soft delete) and Q14 (naming).

The report also proposed the full API contract (9 endpoints, error format, `ItemSummary`/`BasketOut` shapes), the cookie session design and a mapping from diagram 06 methods to service methods. The implement step used these unchanged.

## 4. Decisions made

The AI made every decision below without human approval. The API contract and the extra basket rule are recorded as **Open question 15** in `docs/BUILD_PLAN.md`, marked **"(auto-decided by orchestrator, review)"**. ⚠ = needs human review.

| Ref | Decision | Step |
|---|---|---|
| ⚠ Contract | The readiness report's API contract was used as the "approved contract". The implement prompt still contained the unfilled placeholder `<PASTE APPROVED CONTRACT>`, and the orchestrator header said to use the readiness recommendation. Recorded as Open question 15. | readiness → implement |
| ⚠ Routes | Every route goes under `/api`. Sessions are created by `POST /api/sessions {qr_reference}` instead of `GET /t/{qr_reference}`. | readiness → implement |
| ⚠ Session | The session is an HttpOnly, SameSite=Lax cookie `alfies_session` (Path `/api`, Secure outside development, Max-Age = time left) holding `session_id`. The token is never in the response body. The dev frontend will use Vite's proxy. | readiness → implement |
| ⚠ Expiry / rescan | Fixed 180-minute expiry from `started_at` (no `last_active_at` migration). Rescanning the same table reuses the session (200) and keeps the basket. A different table starts a new session. | readiness → implement |
| ⚠ Basket semantics | Basket routes use the menu `item_id`. Adding an item that is already in the basket adds to its quantity, capped at 99. Quantity is 1–99. PATCH with 0 is rejected (use DELETE). | readiness → implement |
| ⚠ Pricing | Money is sent as two-decimal JSON strings. Every basket read or change refreshes `unit_price` from the current menu price (a display cache), drops soft-deleted lines and recalculates the total with `save_total` (FR13). Unavailable lines stay in the basket, marked `is_available: false`. Blocking checkout because of them is left to Phase 4. | readiness → implement |
| ⚠ New rule | An unavailable basket line can be reduced or removed but not increased (409 `item_unavailable`). The contract didn't cover this case. | implement |
| ⚠ Access | Menu routes are public. Basket routes need a session (401 `session_required` / `session_expired`). | readiness → implement |
| ⚠ Errors | Every error has the body `{"detail": {"code", "message"}}`. 404 `invalid_qr`, 404 `item_not_found` (also for soft-deleted items), 409 `item_unavailable`, 404 `item_not_in_basket`, 422 `quantity_out_of_range` / `invalid_category`. Other request validation errors return 422 `validation_error` with field locations only and no submitted values (NFR12). | readiness → implement |
| ⚠ FR8 | An empty search returns 200 with `categories: []`, `result_count: 0` and "No items match your search." An invalid category returns 422. | readiness → implement |
| ⚠ FR9 (Could) | Implemented as `GET /api/menu/popular?limit=` (1–20): available items only, sorted by `average_rating` (nulls last), then by name. Built because every required feature was done. | readiness → implement |
| Validation layer | Quantity and category ranges are checked in the service layer rather than in Pydantic schemas, so the business rules stay in services. | implement |
| Diagram 06 mapping | `validateReference`/`startSession` live in `TableService`/`CustomerSessionService` (they need DB access). The diagram was **not** changed. | implement |
| Test fixture | Added an `api` fixture that runs API requests on the rolled-back test session. | implement |
| Test file | Gap tests went into a new `test_phase2_verification.py` rather than editing the implement step's test files. | test |
| Plan | Phase 2 ticked as done in BUILD_PLAN.md, with test-step notes, because every Must passed. | test |

## 5. What was implemented

From commit `ed02228` (and `abbf221` for the extra tests). Layers follow CLAUDE.md: API → services → data access.

| Area | Files | What they do |
|---|---|---|
| Data access | `app/data/repositories/basket_repository.py` (18 lines changed), `menu_repository.py` (+10) | `get_for_session(..., for_update=True)` locks the basket row (`SELECT … FOR UPDATE`) so concurrent changes run one after the other. The menu repository gained 10 lines of additions that the menu service uses. |
| Domain errors | `app/services/errors.py` | `InvalidTableReference`, `SessionNotFound`, `SessionExpired`, `ItemNotFound`, `ItemUnavailable`, `ItemNotInBasket`, `InvalidQuantity` (plus category validation). |
| Table / session service | `app/services/qr_table.py` | `TableService.validate_reference`, and `CustomerSessionService.start_session(reference, existing_session_id)` (reuses the session for the same table) and `get_session` (checks expiry). |
| Menu service | `app/services/menu.py` | `MenuService.get_items(category)` grouped by category, `search_items(keyword, category)` (a blank keyword falls back to `get_items`), `get_item_details(item_id)` (raises `ItemNotFound` for missing or soft-deleted items), `get_popular_items(limit)` (FR9). |
| Basket service | `app/services/basket_checkout.py` | `BasketService.get_basket`, `add_item` (FR6 availability check, merge, 99 cap), `update_quantity`, `remove_item`, `recalculate` (refresh prices, drop deleted lines, save the Decimal total). Every change runs in one transaction under the row lock. |
| Schemas | `app/schemas/{common,session,menu,basket}.py` | Pydantic request and response models. Money is sent as two-decimal strings. Includes `ItemSummary` and `BasketOut`, and the error body. |
| API | `app/api/deps.py`, `errors.py`, `sessions.py`, `menu.py`, `basket.py`; `app/main.py` | `get_db`, `get_current_session` (cookie). Exception handlers turn domain errors and validation errors into `{"detail": {code, message}}`. Routers are registered in `main.py`. |
| Tests | `tests/conftest.py` (+13, `api` fixture), `tests/integration/factories.py`, `test_phase2_sessions.py`, `test_phase2_menu.py`, `test_phase2_basket.py`, `test_phase2_verification.py` | See §6. |
| Docs | `docs/BUILD_PLAN.md` | Phase 2 tasks ticked, Phase 2 notes, Open question 15 added, Phase 2 marked done by the test step. |

The OpenAPI paths generated after implement were `/api/basket`, `/api/basket/items`, `/api/basket/items/{item_id}`, `/api/menu`, `/api/menu/items/{item_id}`, `/api/menu/popular`, `/api/sessions`, `/api/sessions/current` and `/health`.

No Alembic migration was added, and diagrams 06/07/10 were not changed. The dev server wasn't run by hand because the dev database isn't seeded.

## 6. Testing

**Runs (from the transcripts):**

| When | Command | Result |
|---|---|---|
| implement, baseline | `pytest -q` | **101 passed** (Phase 1 suite) |
| implement | `pytest -q` on the three new Phase 2 files | **70 passed**, 5 warnings (`HTTP_422_UNPROCESSABLE_ENTITY` deprecated; see §7) |
| implement | `sed` fix, then `ruff format . && ruff check . && pytest -q` | 3 files reformatted, ruff "All checks passed!", **171 passed**, 1 warning |
| implement | OpenAPI generation + `ruff format --check .` | 9 paths listed; 64 files already formatted |
| test | `pytest tests/integration/test_phase2_verification.py -q` | **10 passed**, 1 warning (first run) |
| test | `pytest -q ; ruff check . ; ruff format --check .` | **181 passed**; ruff check **failed** (2 × E501); format check **failed** (1 file) — see §7 |
| test | `ruff format . && ruff check . && ruff format --check . && pytest -k "phase2 or fr or nfr9 or d07 or session"` then `pytest -q` | ruff clean; **114 passed, 67 deselected**; full suite **181 passed**, 1 warning |

The one warning in the final runs is the existing Starlette deprecation warning about using `httpx` with `TestClient`.

**Test functions per new file** (counts of `def test_`): `test_phase2_basket.py` 29, `test_phase2_menu.py` 21, `test_phase2_sessions.py` 15, `test_phase2_verification.py` 10. That makes 75 functions. Parametrisation makes them 80 collected tests (70 in implement and 10 in test, from 101 to 181).

**Requirement → test → result** (from `build-logs/phase-02/03-test.md`):

| Requirement | Test(s) | Result |
|---|---|---|
| FR1/FR2: a valid QR gives a session and the table | `test_fr1_scan_valid_qr_starts_session_with_httponly_cookie`, `test_fr1_start_session_creates_session_with_empty_basket`, `test_fr1_validate_reference_finds_table`, `test_fr2_rescan_same_table_returns_existing_session`, `test_fr2_scan_different_table_starts_new_session` | PASS |
| FR1: an unknown QR gives an error and creates no session | `test_fr1_invalid_qr_returns_clear_error_and_no_session`, `test_fr1_invalid_reference_creates_no_session`, `test_d07_invalid_table_branch_shows_qr_error_and_creates_no_session` | PASS |
| FR3: the menu lists every category | `test_fr3_menu_lists_every_category`, `test_fr3_menu_grouped_by_category_with_availability`, `test_fr3_soft_deleted_items_hidden` | PASS |
| FR4/FR5: item details (name, image, description, price, rating) | `test_fr4_item_details`, `test_fr5_item_details_include_average_rating`, `test_fr4_fr5_item_detail_fields_present`, `test_fr4_unknown_or_deleted_item_is_404` | PASS |
| FR6: a disabled item is rejected and the basket is unchanged | `test_fr6_unavailable_item_cannot_be_added`, `test_fr6_disabled_item_rejected_and_basket_unchanged`, `test_fr6_service_disabled_item_rejected_and_lines_unchanged`, `test_fr6_service_rejects_unavailable_item` | PASS |
| FR7: search by name or keyword (any case), category filter | `test_fr7_search_matches_name_case_insensitive`, `test_fr7_search_matches_description`, `test_fr7_filter_by_category`, `test_fr7_search_within_category`, `test_fr7_invalid_category_is_422` | PASS |
| FR8: no-results message | `test_fr8_no_results_returns_empty_list_and_message`, `test_fr8_empty_category_returns_message` | PASS |
| FR10–FR13: add, merge, update, reject 0 or negative, remove, totals | `test_fr10_fr13_basket_walkthrough_totals_correct_after_every_step`, `test_fr10_add_same_item_twice_adds_to_quantity`, `test_fr11_update_quantity_out_of_range_is_422`, `test_fr13_total_recalculates_on_every_change`, `test_fr13_total_has_no_float_drift`, `test_fr12_basket_shows_name_price_quantity_subtotal_and_total` | PASS |
| NFR9 / Q14: the basket is unchanged when the session reconnects | `test_nfr9_reconnect_returns_identical_basket`, `test_nfr9_basket_survives_lost_connection`, `test_nfr9_rescan_same_table_keeps_basket` | PASS |
| Session isolation | `test_session_isolation_cannot_read_or_modify_other_basket`, `test_session_isolation_service_layer`, `test_baskets_are_separate_per_session` | PASS |
| Diagram 07 (QR → menu → add to basket) | `startSession`, `validateReference`, `getItems`, `addItem`, `isAvailable`, valid/invalid table branches and available/unavailable item branches each map to the tests above (`test_d07_item_unavailable_branch_rejects_with_message`, `test_fr6_unavailable_item_listed_and_marked`, …) | PASS |
| Lint / format | `ruff check`, `ruff format --check` | PASS |

**Limits of the testing:**
- The diagram 07 screen steps ("Display digital menu", "Display updated basket", "Display unavailable message", "Display QR code error") and the customer's own actions have no tests, because the frontend comes in Phase 6/7. Only the API error codes and messages are tested.
- Two truly simultaneous requests on one basket aren't tested. The row-locking code is in place, but proving it needs committed data on two connections. This is left to the Phase 9 load test.
- FR9 has tests in the implement step's files, but the test step's checklist didn't list it.

## 7. Errors and fixes

| # | Step | Symptom | Cause | Fix |
|---|---|---|---|---|
| 1 | implement | The first pytest run of the new files: 70 passed, but with 5 warnings `'HTTP_422_UNPROCESSABLE_ENTITY' is deprecated. Use 'HTTP_422_UNPROCESSABLE_CONTENT' instead.` | `app/api/errors.py` used the deprecated Starlette constant. | `sed` replaced it with `HTTP_422_UNPROCESSABLE_CONTENT`. The next full run had 171 passed and only the pre-existing warning. |
| 2 | implement | `ruff format .` reformatted 3 files. | New code wasn't formatted yet. | Formatted in the same command. `ruff check` and `ruff format --check` were clean afterwards. |
| 3 | test | `Read docs/diagrams/07-sequence-scan-browse-add.mmd` → "File does not exist." | The AI guessed the wrong file name. The real file is `07-sequence-qr-basket.mmd`. | Found it with Glob `docs/diagrams/07*` and read the correct file. |
| 4 | test | The combined command exited with code 1: `ruff check` reported `E501 Line too long (101 > 100)` twice in `tests/integration/test_phase2_verification.py` ("Found 2 errors"), and `ruff format --check` said "1 file would be reformatted". Pytest itself had 181 passed. | Lines in the new test file were too long and the file wasn't formatted. | Two edits to the test file, then `ruff format .`. Ruff was clean and 181 passed on the re-run. |

No test failed in either step. The new tests passed on their first run (70 in implement, 10 in test), so the test step found no bugs in the application code. The orchestrator didn't need its fix-attempt loop.

## 8. Permission denials / tooling problems

The session runs unattended with no approval surface, so any Bash command that needed approval was denied automatically. `build-logs/ALERTS.md` recorded 2 denials for Phase 2, both in implement. Readiness and test had none.

| Step | Denied command (summary) | Reason given | Workaround |
|---|---|---|---|
| implement | `cd backend && git ls-files . \| grep -v … ; cat .env \| sed 's/=.*/=.../'` | changes directory before a version-control command | Used Glob to list backend files and Grep (`^[A-Z_]+=`) to see the `.env` variable names. |
| implement | `git -C <repo> status --short` (final changed-file check) | requires approval | **None.** The changed-file list wasn't confirmed with git in that step. The orchestrator's commit `ed02228` and RUN_LOG show the actual file list (22 files). |

Other tooling notes:
- Starlette's `TestClient`/`httpx` deprecation warning appears in every pytest run. It was there before this phase and doesn't block anything.
- `ALERTS.md` suggests adding safe commands to `ALLOWED_TOOLS` in `scripts/run_phases.py`.
- In this summary step, a read-only Bash command that combined `ls`, `git log --stat` and `wc -c` was also denied (multiple operations). The same information came from a single `git log --stat` and the Glob/Grep tools.

## 9. AI assistance

Claude (model `claude-opus-5-5`, via Claude Code) carried out every step, running unattended under `scripts/run_phases.py`. Each prompt is the per-phase prompt from `docs/PHASE_PROMPTS.md`, with an orchestrator header added.

| Prompt | Purpose | How the output was checked or changed |
|---|---|---|
| [01-readiness.prompt.md](../../build-logs/phase-02/01-readiness.prompt.md) | Readiness check: confirm Phase 1 is in place, propose the API contract, session design and service mapping; no code | The implement step used the report as-is as the "approved contract". No human reviewed it. Its claims about the repositories held up when implement read the code. |
| [02-implement.prompt.md](../../build-logs/phase-02/02-implement.prompt.md) | Implement services, API, schemas and tests for FR1–FR13 | The prompt still contained the placeholder `<PASTE APPROVED CONTRACT>`, and the header told the AI to use the readiness report instead and record it as auto-decided. Its own pytest and ruff runs checked the output (171 passed), along with an OpenAPI generation check. It added one rule beyond the contract (§4). |
| [03-test.prompt.md](../../build-logs/phase-02/03-test.prompt.md) | Independently test and verify the phase against the requirement checklist and diagram 07 | Reviewed the implement tests, added 10 tests for gaps, fixed lint in its own file, and re-ran the full suite (181 passed) and ruff. Phase 2 was ticked only after all checks passed. |
| [04-summary.prompt.md](../../build-logs/phase-02/04-summary.prompt.md) | Produce this build log | Written from the logs and git history only. |

No human edited or reviewed any AI output during this phase.

## 10. Outstanding issues and follow-ups

1. **Human review of Open question 15** (the Phase 2 API contract, the cookie session, and the extra rule for unavailable lines), plus the earlier auto-decided Open questions 1, 3, 4, 9–12 and 14 in `docs/BUILD_PLAN.md`.
2. **Concurrency test:** prove that the basket row lock serialises two simultaneous requests (with committed data on two connections). This is planned for the Phase 9 load test.
3. **Seed the dev database:** set `SEED_MANAGER_PASSWORD` in `backend/.env` and run `python -m app.data.seed`, so the API can be tried by hand. This was carried over from Phase 1.
4. **Phase 4:** checkout must re-check basket lines marked `is_available: false` and block checkout because of them. FR9 "popular" should take order counts into account once paid orders exist.
5. **Phase 6/7:** frontend screens for diagram 07's "Display …" steps; the Vite dev proxy for `/api` so the cookie works same-origin.
6. Possible later change: a sliding session expiry would need a `last_active_at` column (a migration).
7. Consider allowing safe read-only `git status` shapes in `ALLOWED_TOOLS` in `scripts/run_phases.py` (per `ALERTS.md`).
8. Starlette `httpx`/`TestClient` deprecation warning (there before this phase).
