# Phase 3: Admin authentication and menu management

Build record for the stage two report. Sources: the Phase 3 section of `build-logs/RUN_LOG.md`, the step reports in `build-logs/phase-03/`, and `git log --stat feat/phase-2-customer-core..HEAD`.

## 1. Overview

| Item | Detail |
|---|---|
| Goal | Manager login, then add, edit, disable/enable and confirmed soft-delete of menu items (UC-11 to UC-14, FR18, FR19, NFR7) |
| Outcome | Implemented and verified: 263 backend tests pass, ruff clean, 1 frontend test passes |
| Final status | **PASS** (test step). `docs/BUILD_PLAN.md` Phase 3 ticked |
| Runs | Readiness failed on the first attempt (2026-12-04) because of a usage limit. The phase was resumed on 2026-12-05 19:03:36 and passed all four steps |

## 2. Branch and commits

Branch `feat/phase-3-admin-auth-menu`, based on `feat/phase-2-customer-core`.

| Hash | Message |
|---|---|
| `23f62e7` | Enhance documentation and optimize session models for cost efficiency (CLAUDE.md, REQUIREMENTS.md, run_phases.py, RUNNING_PHASES.md, PHASE_PROMPTS.md). Not Phase 3 code, but it falls inside the `feat/phase-2-customer-core..HEAD` range |
| `9525aee` | feat(phase-3): admin authentication & menu management |
| `2ac6a83` | test(phase-3): verify admin authentication & menu management |

The implement commit changed 25 files (+1827 / −43). The test commit changed 2 files (+116 / −21).

## 3. Readiness findings

Readiness ran twice. The first run (`01`) produced no report because the session hit its usage limit. The second run (`02`) passed with no blockers.

| Type | Finding |
|---|---|
| Decided | Open question 12: hard vs soft delete. Soft delete was already decided and the schema supports it (`is_deleted`, `deleted_at`). `order_item.item_id` is `ON DELETE RESTRICT` |
| Open | Open question 13: edit of item and price. Not decided. Readiness recommended a full PATCH edit including price |
| Gap | A new `admin_session` table was needed, with a migration and ERD/class diagram updates |
| Warning | The login rate limiter is in-process only, so it resets on restart |
| Warning | Image upload deferred. Items take an image URL only |

## 4. Decisions made

Items marked **[AUTO]** were decided without a human and need review.

| # | Decision | Flag |
|---|---|---|
| D1 | Delete is a soft delete (Q12, already decided) | Decided in the design |
| D2 | Edit allowed, including price, through a PATCH partial update | **[AUTO]**, Q13 |
| D3 | Auth design recorded as Open question 16: Argon2 hashing, server-side `admin_session` table with a token hash, HttpOnly SameSite=Strict cookie `alfies_admin`, 8 h absolute and 30 min idle expiry | **[AUTO]** |
| D4 | Added a `last_seen_at` column so the idle timeout can be enforced | **[AUTO]** |
| D5 | The Origin check uses the existing `CORS_ORIGINS` setting, not a new `FRONTEND_ORIGIN` | **[AUTO]** |
| D6 | Price validation is `>= 0`. The readiness report said "above 0", which conflicts with the data dictionary. The implement step followed the data dictionary | **[AUTO]**, conflict between sources |
| D7 | Login rate limit (5 failures in 15 min, 429) is in-process; no lockout columns on `manager` | **[AUTO]** |
| D8 | Open baskets show a new price after an edit. Treated as intended under FR13 | **[AUTO]** |
| D9 | The "insufficient role" 403 test overrides the permission policy so that only `admin` may delete | **[AUTO]** |
| D10 | Diagrams rendered with `npx -p @mermaid-js/mermaid-cli` because `mmdc` was not on PATH | **[AUTO]** |

## 5. What was implemented

| Area | Files | Purpose |
|---|---|---|
| Auth service | `backend/app/services/auth.py` | Login and logout, Argon2 check, session creation, the action-to-role permission table (`authorise`) |
| Session model and migration | `backend/app/models/admin_session.py`, `backend/migrations/versions/0002_admin_session.py` | Stores the SHA-256 token hash, manager, timestamps |
| Session repository | `backend/app/data/repositories/admin_session_repository.py` | Session persistence |
| Menu service | `backend/app/services/menu.py` | Add, update, disable/enable, two-step delete. Soft delete also removes the item from open baskets |
| Errors | `backend/app/services/errors.py`, `backend/app/api/errors.py` | Domain errors mapped to 401, 403, 409, 428, 429 |
| Admin API | `backend/app/api/admin.py`, `backend/app/schemas/admin.py` | Routes under `/api/admin` and request validation |
| Dependencies | `backend/app/api/deps.py` | Loads the session and manager, returns 401 when there is no valid session |
| Repositories and models | `menu_repository.py`, `basket_repository.py`, `models/manager.py`, `models/enums.py` | Soft-delete method, basket cleanup, role enum |
| Config | `backend/app/core/config.py`, `backend/.env.example` | Session and idle lifetimes, rate limit settings |
| Diagrams | `docs/diagrams/04`, `06`, `09`, `10` `.mmd` | Updated to match the implementation |

The delete flow is two-step. `POST .../delete-request` returns a 5-minute signed `confirmation_token`. `DELETE` needs that token: a missing token gives 428, an invalid or expired one gives 409.

## 6. Testing

| Step | Result |
|---|---|
| Implement (`03`) | 258 backend tests pass, ruff clean |
| Test (`04`) | 263 backend tests pass (82 in `test_phase3_admin.py`), ruff clean, frontend 1/1 |

Requirement to test to result (from `04-test`):

| Requirement | Test(s) | Result |
|---|---|---|
| NFR7: 401 on every admin route | `admin_routes_reject_unauthenticated`, `reject_forged_cookie`, `admin_route_discovery_finds_every_known_route` | Pass |
| NFR7: wrong role gets 403 | `manager_with_insufficient_role_gets_403`, `logged_in_without_permission_gets_403`, `every_admin_action_route_has_a_403_test` | Pass |
| NFR7: login, hash only, rate limit | `login_sets_httponly_strict_cookie_and_me_works`, `session_table_stores_only_token_hash`, `login_rate_limited_after_five_failures` | Pass |
| UC-12 / FR18: added item visible to customers | `fr18_add_menu_item_visible_to_customers` | Pass |
| FR6 / UC-14: disabled item cannot be added | `fr6_disabled_item_visible_but_cannot_be_added` | Pass |
| FR19 / UC-13: delete needs confirmation | `delete_request_alone_deletes_nothing`, `delete_without_confirmation_is_428`, `delete_with_bad_confirmation_is_409`, `confirmed_delete_hides_item_clears_baskets_keeps_orders` | Pass |
| FR13 / FR18: edit keeps order history | `fr18_update_item_price_keeps_order_history`, `fr13_open_basket_picks_up_edited_price` | Pass |

## 7. Errors and fixes

| Step | Symptom | Cause | Fix |
|---|---|---|---|
| Readiness (`01`) | FAIL, no STATUS block. Report reads "You've hit your 5-hour limit" | Usage limit reached during the session | Run stopped by the user (quit, resume later). Readiness re-run on resume (`02`), passed |
| Implement (`03`) | `mmdc: command not found` (exit 127) | Mermaid CLI not on PATH | Rendered via `npx -p @mermaid-js/mermaid-cli`. All four diagrams rendered |
| Test (`04`) | Read of `docs/diagrams/09-admin-auth-sequence.mmd` failed: file does not exist | Wrong file name; the real file is `09-sequence-auth-admin.mmd` | Found with Glob and read the correct file |
| Test (`04`) | Admin-route 401 test found no routes and skipped silently | FastAPI 0.165 wraps included routers in `_IncludedRouter`, so a plain `app.routes` loop sees nothing | Walk `original_router`, cross-check against OpenAPI, add a guard test that fails if no routes are found |

## 8. Permission denials and tooling problems

- **Implement (`03`):** `Bash: cd .. && git status --short` was denied by the permission system. Nobody could approve it, so the step did not retry. The changed-file list in its report was built from its own edits, not from git.
- **Readiness (`01`):** the usage limit stopped the session. This was a tooling and quota problem, not a permission denial.

## 9. AI assistance

| Prompt | Used for | How output was checked or changed |
|---|---|---|
| [01-readiness.prompt.md](../../build-logs/phase-03/01-readiness.prompt.md) | First readiness check | Produced no report (usage limit). Re-run |
| [02-readiness.prompt.md](../../build-logs/phase-03/02-readiness.prompt.md) | Readiness check, resumed run | Recommended Q13 and the auth design; the implement step adopted them automatically, flagged for review (D2 to D7) |
| [03-implement.prompt.md](../../build-logs/phase-03/03-implement.prompt.md) | Implementation of the auth service, menu service, API, migration, diagrams and tests | Lint and 258 tests run by the step. Diagram render needed a workaround. Changed-file list not confirmed against git |
| [04-test.prompt.md](../../build-logs/phase-03/04-test.prompt.md) | Verification and test gaps | Fixed the silently skipping route-discovery test and added role-403, discovery and post-delete order tests. Ticked Phase 3 |
| [05-summary.prompt.md](../../build-logs/phase-03/05-summary.prompt.md) | This document | Built from the sources listed at the top. No other files changed |

## 10. Outstanding issues and follow-ups

| Item | Status |
|---|---|
| Login rate limiter is in-process and resets on restart; not shared between workers | Deferred to Phase 9 |
| Image upload not built; items take an image URL only | Deferred |
| Open question 13 (edit and price) was decided automatically | Needs human review |
| Diagram 02 (use cases) has no edit-item use case | Not done. Follow-up |
| Changed-file list from the implement step was not checked against git (read-only git status was denied) | Verify with `git diff --stat` |
| Price rule conflict: `> 0` in readiness, `>= 0` in the data dictionary and implementation | Confirm the rule and align the docs |
| `01-readiness.md` contains only the usage-limit message, so that run has no report | Recorded here; no action needed |
