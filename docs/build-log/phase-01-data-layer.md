# Phase 1 — Data layer: build log

Factual record of Phase 1 for the stage two implementation report. Sources: `build-logs/phase-01/` (prompts, reports, action logs, transcripts), the Phase 1 section of `build-logs/RUN_LOG.md`, `build-logs/ALERTS.md`, and `git log --stat chore/models-and-database-connection..HEAD`. All times are 2026-12-04, local time.

## 1. Overview

| | |
|---|---|
| Goal | Build the data layer: PostgreSQL schema as an Alembic migration with real DB constraints, ORM models, repositories and a seed script, aligned with diagrams `06` (class) and `10` (ERD), with the Open questions that affect the schema resolved. |
| Branch | `feat/phase-1-data-layer`, from `chore/models-and-database-connection` |
| Run | Unattended, driven by `scripts/run_phases.py` (max fix attempts 2, step timeout 90 min, default model). |
| Steps | readiness → **PASS** (15:23:25), implement → **WARN** (15:31:43), test → **PASS** (15:34:06) |
| Outcome | 11-table schema migrated (`0001`), models, 6 repositories, idempotent seed, diagrams 06 and 10 updated. 101 pytest tests pass against the test database; `ruff check` and `ruff format --check` clean; diagram 10 renders. Phase 1 ticked in `docs/BUILD_PLAN.md`. |
| Final status | **PASS with warnings.** The dev database is migrated but **not seeded**, and every schema decision was auto-decided and still needs human review. |
| Cost / time (from RUN_LOG) | readiness 1m39s / 12 turns / $0.50; implement 8m17s / 80 turns / $2.63; test 2m22s / 23 turns / $0.95 — total about 12m18s and $4.08 (excluding the aborted first attempt, see §7). |

## 2. Branch and commits

`git log chore/models-and-database-connection..HEAD` (newest first):

| Hash | Message | Files |
|---|---|---|
| `e383a96` | test(phase-1): verify data layer | `backend/tests/integration/test_phase1_verification.py` (+288), `docs/BUILD_PLAN.md` (+3/−1) |
| `97e9489` | feat(phase-1): data layer | 36 files, +2519/−164 (see §5) |
| `23597b4` | fix script to handle unexpected events in phase runner | `scripts/run_phases.py` (+40/−7) — orchestrator fix made between the aborted first run and the resumed run; not Phase 1 application code. |

The readiness step made no commit (it changes no files).

## 3. Readiness findings

Source: `build-logs/phase-01/02-readiness.md`. Status PASS, **no blockers** — every open item was given a reversible default.

**Inconsistencies found in the design (20 in total).** The main ones:

- Naming: class `Table` vs ERD `CAFE_TABLE`; `tableReference` vs `qr_reference`; `image`/`image_url`, `available`/`is_available`.
- Types: `MenuItem.averageRating` is `float` in the class diagram but `DECIMAL(2,1)` in the dictionary; dictionary uses MySQL-style `DATETIME`; ERD uses bare `decimal`/`int`.
- Missing attributes in the class diagram: `menuName`, `username`/`credential_hash`, `Order.createdAt`/`sessionID`, IDs on `BasketItem`/`OrderItem`, `CustomerSession.startedAt` (it held a `tableReference` string instead of a `table_id` FK).
- No `Payment` data class in diagram 06, although the ERD and dictionary have a `PAYMENT` entity.
- `Manager ↔ Menu`: `1 --> 1` in the class diagram, `||--o{` in the ERD, and no FK column anywhere.
- `payment_status` (order) and `payment.status` duplicate state; allowed values were "TBD".
- Category list: dictionary has 3 (`Food / Drink / Merchandise`), the client listed 6.
- Unspecified semantics: whether `basket_item.unit_price` is a snapshot, staleness of stored `basket.total`, "1..*" order lines (can't be a DB constraint), no source for `average_rating`, `manager.role` without allowed values, `provider_reference` not unique (needed for idempotent webhooks).

**Columns later phases need that the ERD lacked:** customer name/email/phone on `customer_order` (client Q1); `pos_status`, `pos_reference`, `pos_attempts`, `pos_last_attempt_at` (diagrams 03/08, NFR9); `receipt_sent_at`; `payment.idempotency_key` and `updated_at`; `order_item.item_name` snapshot; `menu_item.is_deleted`/`deleted_at`; a new `item_rating` table; manager lockout columns (deferred to Phase 3).

**Warnings:** Open questions 1, 3, 4, 9, 10, 11 and 12 were still open; Alembic was not set up. The report stated `backend/app/models/` was empty — the implement step found this was **wrong** (see §7).

## 4. Decisions made

Every decision below was made by the AI without human approval. They are recorded in the Open questions table of `docs/BUILD_PLAN.md` marked **"(auto-decided by orchestrator, review)"**. ⚠ = needs human review.

| Ref | Decision | Step |
|---|---|---|
| ⚠ Schema | The readiness report's proposed 11-table schema was used unchanged as the "approved schema" (the implement prompt still contained the unfilled placeholder `<PASTE APPROVED SCHEMA …>`). | implement |
| ⚠ Q1 | Use the client's 6 categories as codes (`breakfast`, `lunch`, `light_bites`, `drinks`, `cakes_pastries`, `merchandise`), enforced by a CHECK constraint rather than a Postgres ENUM. | readiness → implement |
| ⚠ Q3 | `payment.status` ∈ {pending, approved, declined, unresolved}; `customer_order.payment_status` ∈ {pending, paid, declined, unresolved}, default pending. Added `payment.idempotency_key` (UNIQUE), `updated_at`, and a partial unique index on `provider_reference`. | readiness → implement |
| ⚠ Q4 | New `item_rating` table: one rating per `order_item`, SMALLINT 1–5; `menu_item.average_rating` is a cached `NUMERIC(2,1)`. | readiness → implement |
| ⚠ Q9 | Customer name/email (required) and phone (optional) stored on `customer_order`, not the session (NFR12). `order_item` snapshots `item_name`. | readiness → implement |
| ⚠ Q10 | `pos_status` (pending/sent/confirmed/failed), `pos_reference`, `pos_attempts`, `pos_last_attempt_at`, `receipt_sent_at` on `customer_order`. | readiness → implement |
| ⚠ Q11 | No `manager_id` FK; Manager↔Menu removed from diagrams 06 and 10. | readiness → implement |
| ⚠ Q12 | Soft delete (`is_deleted` + `deleted_at` with a consistency CHECK); `order_item → menu_item` ON DELETE RESTRICT, `basket_item → menu_item` ON DELETE CASCADE. | readiness → implement |
| ⚠ Q14 (new row) | Class names `CafeTable`/`Order`; ERD attribute names win; `TIMESTAMPTZ` and identity keys; ORM models stay in `app/models`, repositories in `app/data/repositories`; dev QR references are `alfies-table-NN`. | implement |
| ⚠ Draft models | Dropped `customer_session.last_active_at` and `customer_order.status` from the pre-existing draft models (not in the approved schema). | implement |
| Seed config | Seed reads `SEED_MANAGER_USERNAME` (default `manager`) and `SEED_MANAGER_PASSWORD` via app settings; both added to `.env.example`. | implement |
| Test strategy | Tests migrate the test DB with Alembic (not `create_all`) and run each test in a rolled-back transaction. | implement |
| Docs | Updated `CLAUDE.md` commands (alembic, seed) and Known gaps. | implement |
| Deferred | Manager lockout columns wait for a Phase 3 migration. | readiness |
| Verification | Seed command tested by calling `main()` with a monkeypatched `SessionLocal`/settings inside the rolled-back transaction, not as a separate process. Rendered diagram written to `build-logs/phase-01/`, not `docs/`. | test |

## 5. What was implemented

From commit `97e9489` (and `e383a96` for the extra tests).

| Area | Files | What they do |
|---|---|---|
| Migrations | `backend/alembic.ini`, `backend/migrations/env.py`, `script.py.mako`, `versions/0001_initial_schema.py` (326 lines) | Alembic setup and one initial migration creating 11 tables (10 from the ERD + `item_rating`) with CHECK, UNIQUE, FK, NOT NULL and DEFAULT constraints, partial indexes, and a working `downgrade()`. Generated with `alembic revision --autogenerate --rev-id 0001` against the test DB, then hand-edited. |
| ORM models | `backend/app/models/{base,enums,table,menu,customer_session,basket,order,payment,manager,rating,__init__}.py` | Rewritten from earlier drafts to the readiness schema. Money is `NUMERIC(10,2)` ↔ `Decimal`. Methods follow diagram 06 in snake_case. |
| Repositories | `backend/app/data/repositories/{base,table,menu,basket,order,manager,rating}_repository.py`, `__init__.py` | One per area. They add/flush but never commit — the service layer will own transactions. Cover table lookup by QR reference, session creation, menu listing/filter/search (soft-deleted hidden), basket lines, order creation with price/name snapshot, payment lookups, unresolved/awaiting-POS queries, rating averages, manager lookup. |
| Seed | `backend/app/data/seed.py` (218 lines) | `python -m app.data.seed`: 1 menu, 15 items over the 6 categories (3 unavailable), tables `alfies-table-01`…`10`, one manager with an Argon2-hashed password from `SEED_MANAGER_PASSWORD`. Refuses to run without the password; idempotent. |
| Config | `backend/app/core/config.py`, `backend/.env.example` | Seed manager settings. |
| Tests | `backend/tests/conftest.py`, `tests/integration/{factories,test_migrations,test_constraints,test_repositories,test_seed}.py`, `test_phase1_verification.py` | See §6. |
| Diagrams | `docs/diagrams/10-entity-relationship-diagram.mmd`, `06-class-diagram.mmd` | New columns, `ITEM_RATING`, `Payment` and `ItemRating` classes, Manager→Menu removed. Both rendered with mermaid-cli during implement. |
| Docs | `docs/BUILD_PLAN.md`, `CLAUDE.md` | Phase 1 tasks ticked, decisions recorded, Phase 1 marked ✅; CLAUDE.md commands and Known gaps updated. |

The dev database (port 5432) was migrated to `0001` (upgrade → downgrade → upgrade ran successfully, `alembic current` checked). It was **not** seeded.

## 6. Testing

**Runs (from the transcripts):**

| When | Command | Result |
|---|---|---|
| implement, 1st run | `ruff format . && ruff check --fix . ; pytest -q` | ruff: 1 E501 remaining; pytest **1 failed, 93 passed** |
| implement, 2nd run | `ruff format . && ruff check . && pytest -q` | **94 passed**, 1 warning |
| implement, final | `ruff check . && ruff format --check . && pytest -q` | **94 passed**, 1 warning |
| implement | `alembic upgrade head && downgrade base && upgrade head && current` (dev DB) | succeeded, at `0001` |
| implement | mermaid-cli render of diagrams 10 and 06 | both rendered (temporary SVGs deleted) |
| test | `pytest -v` | **101 passed**, 1 warning |
| test | `ruff check . ; ruff format --check .` | check passed; format **failed** on 1 file (fixed, see §7) |
| test | `ruff format <file> && ruff format --check . && ruff check .` | clean |
| test | mermaid-cli render of diagram 10 | rendered to `build-logs/phase-01/10-entity-relationship-diagram.svg` |
| test | `pytest -q` (final) | **101 passed**, 1 warning |

The one warning in every run is the existing Starlette deprecation warning about using `httpx` with `TestClient`.

**Test functions per file** (counts of `def test_`; parametrisation expands these to the 101 collected tests): `test_constraints.py` 36, `test_repositories.py` 24, `test_phase1_verification.py` 7, `test_seed.py` 6, `test_migrations.py` 4, `test_health.py` 2.

**Requirement → test → result** (from `build-logs/phase-01/04-test.md` and the test files):

| Requirement / constraint | Test(s) | Result |
|---|---|---|
| Migration up → down → up | `test_migration_downgrades_to_base_and_upgrades_again` | PASS |
| Migration creates all 11 tables and matches models | `test_migration_creates_every_table`, `test_migration_matches_orm_models` | PASS |
| price ≥ 0 | `test_menu_item_price_cannot_be_negative[×2]` | PASS |
| quantity > 0 (FR11) | `test_fr11_basket_quantity_must_be_positive[0,-1]`, `test_order_item_rejects_invalid_values[quantity-0]` | PASS |
| rating 1–5 | `test_rating_must_be_between_1_and_5[0,6]`, `test_menu_item_average_rating_must_be_between_1_and_5` | PASS |
| FR1 unique `qr_reference` | `test_fr1_qr_reference_is_unique` | PASS |
| One basket per session | `test_one_basket_per_session` | PASS |
| Category is one of 6 codes (Q1) | `test_menu_item_category_must_be_one_of_the_six_codes[×4]` | PASS |
| Valid payment statuses (Q3) | `test_order_columns_reject_invalid_values[payment_status-*]`, `test_payment_rejects_invalid_values[status-*]` | PASS |
| Other FKs, unique keys, soft delete, POS status, manager role | remaining tests in `test_constraints.py` | PASS |
| FR1 | `test_fr1_find_table_by_qr_reference` | PASS |
| FR2 | `test_fr2_new_session_is_linked_to_table_and_has_empty_basket`, `test_session_ids_are_unique` | PASS |
| FR3 | `test_fr3_list_items_hides_soft_deleted_items`, `test_fr3_list_items_includes_unavailable_items_unless_asked` | PASS |
| FR4 | `test_fr4_menu_item_details_and_price` | PASS |
| FR7 / FR8 | `test_fr7_filter_by_category`, `test_fr7_search_matches_name_or_description_case_insensitively`, `test_fr7_search_treats_wildcards_literally`, `test_fr8_search_with_no_match_returns_empty_list` | PASS |
| FR10 / FR11 | `test_fr10_add_and_remove_basket_lines`, `test_fr11_update_basket_quantity` | PASS |
| FR12 / FR13 (Decimal) | `test_fr12_fr13_basket_subtotals_and_total_use_decimal`, `test_fr13_decimal_prices_add_without_float_drift_after_round_trip` (2.10 + 0.20 == 2.30), `test_fr13_order_and_payment_totals_stay_exact_decimals` | PASS |
| Price/name snapshot on order lines | `test_order_snapshots_item_name_and_unit_price` | PASS |
| FR20 (only paid, undelivered orders go to POS queue) | `test_fr20_list_awaiting_pos_returns_only_paid_undelivered_orders` | PASS |
| Payments / idempotency | `test_update_payment_status_and_is_paid`, `test_payment_lookups_by_idempotency_key_and_provider_reference`, `test_list_unresolved_payments` | PASS |
| Ratings (Q4) | `test_rating_average_is_rounded_to_one_decimal`, `test_rating_average_is_none_without_ratings`, `test_rating_lookup_by_order_item` | PASS |
| Create/read on every table | `test_repositories_create_and_read_every_table` | PASS |
| Seed contents | `test_seed_creates_one_menu_with_two_items_per_category`, `test_seed_includes_at_least_two_unavailable_items`, `test_seed_creates_ten_tables_with_qr_references`, `test_seed_definition_matches_documented_counts` | PASS |
| Seed idempotent with exact counts (1 menu / 15 items / 3 unavailable / 6 categories / 10 tables / 1 manager) | `test_seed_can_run_twice_without_duplicates`, `test_seed_twice_loads_exact_expected_counts`, `test_seed_command_runs_twice_without_errors` | PASS |
| Seed refuses without password | `test_seed_refuses_empty_manager_password`, `test_seed_command_refuses_to_run_without_password` | PASS |
| NFR7 (hashed credentials) | `test_nfr7_manager_stored_with_hash_and_found_by_username`, `test_nfr7_seed_manager_password_is_stored_as_argon2_hash` | PASS |
| NFR8 (no card data) | `test_nfr8_payment_table_stores_no_card_data` | PASS |
| Diagram 10 renders | mermaid-cli | PASS |
| Lint / format | `ruff check`, `ruff format --check` | PASS |

**Limits of the testing:** the up/down/up migration check against the test DB used Alembic's Python API inside pytest, not the `alembic` CLI (the CLI cycle was run only against the dev DB). The seed-command test calls `main()` in-process inside a rolled-back transaction rather than running a separate process.

## 7. Errors and fixes

| # | Step | Symptom | Cause | Fix |
|---|---|---|---|---|
| 1 | first run (15:14) | The first readiness session (`01-readiness.jsonl`, session `b97b5cfd…`) stopped right after a Bash call was denied (15:14:58). It produced no report; its stderr log is empty. RUN_LOG shows the phase started at 15:14:41 and then "Run resumed" at 15:21:45. | The logs do not state the cause directly. Commit `23597b4` "fix script to handle unexpected events in phase runner" (15:20:40) was made between the two runs. | Orchestrator script fixed and the run resumed; the second readiness attempt (`02-readiness`) passed. |
| 2 | implement | Readiness report said `backend/app/models/` was empty; it actually held draft models with conflicting choices (3 categories, `succeeded`/`failed` statuses, `customer_order.status`, `customer_session.last_active_at`). | The readiness step's `ls` was limited and its report was inaccurate. | Draft models were rewritten to match the readiness schema; dropped columns recorded as a decision. |
| 3 | implement | `pytest`: `FAILED tests/integration/test_repositories.py::test_fr7_search_matches_name_or_description_case_insensitively` (AssertionError); 1 failed, 93 passed. | Test bug: the factory creates items with category `drinks` by default, so the toastie used in the test had the wrong category. | Test edited; next run 94 passed. |
| 4 | implement | `ruff check`: `E501 Line too long (107 > 100)` — "Found 2 errors (1 fixed, 1 remaining)". | Long line in `migrations/versions/0001_initial_schema.py`. | Line edited; ruff clean on the next run. |
| 5 | implement | `python -m app.data.seed` exited 1: "SEED_MANAGER_PASSWORD is not set. Add it to backend/.env (see .env.example)." | No `SEED_MANAGER_PASSWORD` in `backend/.env`; attempts to pass it as an env-var prefix were denied (see §8). | **Not fixed.** The AI chose not to write a password into `.env` itself. Dev DB left unseeded. The refusal is the intended safeguard and is covered by tests. |
| 6 | test | `ruff format --check` failed: `tests/integration/test_phase1_verification.py` "would be reformatted" (line 204). | New test file not formatted. | `ruff format` on that file; checks clean afterwards. |

No test failed in the test step. No fix-attempt loop by the orchestrator was needed (test attempt 1 passed).

## 8. Permission denials / tooling problems

The session runs unattended with no approval surface, so any Bash command needing approval was denied automatically. `build-logs/ALERTS.md` recorded 5 denials in implement and 3 in test (plus 1 in the aborted first readiness run).

| Step | Denied command (summary) | Reason given | Workaround |
|---|---|---|---|
| readiness (aborted run) | `for f in app/models/*.py …; do cat "$f"; done; ls …` | variable can't be checked | — (session ended, see §7 #1) |
| implement | `for f in app/models/*.py …; do cat $f; done` | variable can't be checked | Re-run as plain `cat` of explicit files. |
| implement | alembic up/down/up chained with `SEED_MANAGER_PASSWORD="$(python -c …)" python -m app.data.seed` | quoted text can't be checked | Alembic cycle re-run without the seed part (succeeded). |
| implement | `python -m app.data.seed; echo exit=$?` | variable can't be checked | Re-run without `echo $?` (showed the expected refusal). |
| implement | `SEED_MANAGER_PASSWORD=local-dev-only-change-me python -m app.data.seed` (×2) | multiple operations / env-var prefix | **None** — dev DB left unseeded. |
| implement | `cd backend && ruff … && pytest … && cd .. && git status --short` | cd before a version-control command | Split into two commands. |
| test | compound `grep … \| grep -v … ; grep … \| wc -l; grep -c …` | multiple operations | Replaced with the Grep tool. |
| test | `cd … && mkdir -p … && npx mermaid-cli … ; echo "exit=${PIPESTATUS[0]}"` | variable in braces | Retried without it — denied again (below). |
| test | `cd … && mkdir -p … && npx mermaid-cli …` | cd + write | Re-run from `backend/` with `../` paths, no `mkdir`; succeeded. |

Other tooling notes:
- The rendered `build-logs/phase-01/10-entity-relationship-diagram.svg` was left in the working tree.
- A helper script `build-logs/phase-01/_dbcheck.py` was written during implement to list tables in both databases (both were empty before the migration). It does not appear in the current `build-logs/phase-01/` listing.
- Starlette `TestClient`/`httpx` deprecation warning in every pytest run (pre-existing, non-blocking).
- `ALERTS.md` suggests adding safe commands to `ALLOWED_TOOLS` in `scripts/run_phases.py`.

## 9. AI assistance

All three steps were carried out by Claude (model `claude-opus-5-5`, via Claude Code) running unattended under `scripts/run_phases.py`. Each prompt is the per-phase prompt from `docs/PHASE_PROMPTS.md` with an orchestrator header added.

| Prompt | Purpose | How the output was checked or changed |
|---|---|---|
| [01-readiness.prompt.md](../../build-logs/phase-01/01-readiness.prompt.md) | Readiness check (first attempt) | Aborted after a permission denial; no output used. The orchestrator script was fixed (`23597b4`) and the step re-run. |
| [02-readiness.prompt.md](../../build-logs/phase-01/02-readiness.prompt.md) | Readiness check: list design inconsistencies, missing columns, Open-question defaults, proposed schema; no code | Report used as-is by the implement step. Not reviewed by a human. One claim (`models/` empty) was found to be wrong by the implement step. |
| [03-implement.prompt.md](../../build-logs/phase-01/03-implement.prompt.md) | Implement migration, models, repositories, seed, diagram/plan updates | The prompt still contained the placeholder `<PASTE APPROVED SCHEMA …>`; the header told the AI to use the readiness proposal instead. Output checked by its own pytest/ruff runs (94 passed), the alembic CLI cycle on the dev DB, and mermaid renders. All decisions flagged "(auto-decided by orchestrator, review)". |
| [04-test.prompt.md](../../build-logs/phase-01/04-test.prompt.md) | Independent test & verify of the phase against a checklist | Reviewed the implement work, added 7 tests for gaps, re-ran the full suite (101 passed), ruff and mermaid. Phase ticked only after all checks passed. |
| [05-summary.prompt.md](../../build-logs/phase-01/05-summary.prompt.md) | Produce this build log | Written from the logs and git history only. |

No human edited or reviewed any of the AI output during this phase.

## 10. Outstanding issues and follow-ups

1. **Seed the dev database:** add `SEED_MANAGER_PASSWORD` (choose a real password) to `backend/.env`, then run `python -m app.data.seed` from `backend/`.
2. **Human review of all auto-decided Open questions** (1, 3, 4, 9, 10, 11, 12 and new row 14) in `docs/BUILD_PLAN.md`, and of the schema built from them (§4).
3. Confirm the rewritten models are acceptable — the earlier draft models' choices (3 categories, `succeeded`/`failed`, `customer_order.status`, `customer_session.last_active_at`) were discarded.
4. Manager lockout columns (`failed_login_count`, `locked_until`) deferred to a Phase 3 migration.
5. Rules that the DB can't enforce are left to the service layer in later phases: order must have ≥ 1 line (FR14), `basket.total` recalculation (FR13), only paid orders can be rated, `average_rating` refresh, removing soft-deleted items from open baskets.
6. Decide whether to keep or delete `build-logs/phase-01/10-entity-relationship-diagram.svg`.
7. Consider allowing the denied-but-safe command shapes in `ALLOWED_TOOLS` in `scripts/run_phases.py` (per `ALERTS.md`), particularly so a seed run can happen unattended.
8. Starlette `httpx`/`TestClient` deprecation warning (pre-existing).
