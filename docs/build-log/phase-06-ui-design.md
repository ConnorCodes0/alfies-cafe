# Phase 6: UI design (build log)

## 1. Overview

- **Goal:** Produce the UI design for the customer and admin screens before any frontend code is written. Map every functional requirement to a screen, check the screens against the existing API, and record the gaps for Phases 7 and 8.
- **Outcome:** `docs/ui-design.md` (new), `docs/diagrams/12-screen-flow.mmd` (new), a summary in the empty "User Interface Design" section of the stage one spec, and Phase 6 ticked in `docs/BUILD_PLAN.md`. No application code changed.
- **Final status:** PASS (test step). The implement step was WARN because the Mermaid CLI was not installed at that point. The test step later rendered diagram 12 with `npx`, so the warning was cleared.
- **Run:** started 2026-12-05 19:49:44, finished 19:55:01. Three steps, about $1.52 in total cost (readiness $0.24, implement $0.88, test $0.40).

## 2. Branch and commits

Branch `docs/phase-6-ui-design`, based on `feat/phase-5-pos-notifications`.

| Hash | Message | Step |
|---|---|---|
| (none) | No commit: readiness check changed no files | 1 readiness |
| `96d20b2` | docs(phase-6): ui design | 2 implement |
| `16aa724` | test(phase-6): verify ui design | 3 test |

`git log --stat feat/phase-5-pos-notifications..HEAD` shows the two commits above. Changes: 4 files in `96d20b2` (604 insertions, 6 deletions), 2 files in `16aa724` (9 insertions, 1 deletion).

## 3. Readiness findings

Readiness status: PASS, with no blockers.

| Finding | Type | Resolution |
|---|---|---|
| No rating submission endpoint, and order lines carry no rating state | Gap | Ratings screen shown as read-only stars now. Tap-to-rate added as a Phase 7 task (Open question 19) |
| No admin endpoint returns the category list (code + label) | Gap | Phase 8 to add a `categories` field, falling back to the 6 fixed codes (Open question 20) |
| `OrderOut` has no `table_number` | Gap (optional) | Phase 7 task, marked optional |
| Client answers Q5 (keep disabled items visible) and Q11 (hidden) conflict | Conflict | Followed Q5 and diagram 04. Soft-deleted items stay hidden |
| 15 UI states identified; 10 customer and 6 admin screens mapped to endpoints | Coverage | All states designed in the implement step |

## 4. Decisions made

Items marked **[AUTO]** were decided by the orchestrator (the step had no human to ask). Review them all.

| # | Decision | Source | Flag |
|---|---|---|---|
| D1 | Design goes in a new `docs/ui-design.md`, not in the stage one spec body | readiness | [AUTO] review |
| D2 | Disabled items stay visible with an "Unavailable" text badge, greyed image and no Add button (Q5 over Q11) | readiness + implement | [AUTO] review |
| D3 | Soft-deleted items stay hidden (Open question 20) | implement | [AUTO] review |
| D4 | Ratings shown as read-only stars plus the number. Tap-to-rate section stays hidden until Phase 7 adds the endpoint (Open question 19) | readiness + implement | [AUTO] review |
| D5 | All 6 categories as scrollable chips plus "All"; empty categories hidden on the customer menu | readiness | [AUTO] review |
| D6 | Placeholder branding: coffee brown (#6B4226) and cream (#FFF8F0), green accent (#2E7D32), WCAG 2.2 AA target, system font stack, all in CSS variables | readiness | [AUTO] review |
| D7 | Breakpoints at 600 and 1024 px. Sticky bottom basket bar on phones, side panel on desktop | readiness + implement | [AUTO] review |
| D8 | Plain CSS modules and CSS variables, no UI component library (smaller bundle, NFR3) | readiness | [AUTO] review |
| D9 | Add button shows quantity only ("Add 2 to basket"), so the frontend never calculates a total. Empty basket on checkout redirects to `/basket` | implement | [AUTO] review |
| D10 | Optional admin "Orders needing attention" page, built on Phase 5 admin endpoints | implement | [AUTO] review |
| D11 | Admin category list comes from a future `categories` field, falling back to the 6 fixed codes (Open question 20) | implement | [AUTO] review |
| D12 | UC-15 (staff view orders) treated as covered by the café's external POS, so no screen is needed | test | [AUTO] review |
| D13 | Added `UnresolvedPaymentOut.table_number` as a Phase 8 gap. Either add the field or drop it from the §9 wireframe | test | [AUTO] review |
| D14 | Diagram 12 rendered with `npx` (Mermaid CLI not installed globally). Test SVG deleted afterwards | test | [AUTO] review |
| D15 | Open questions 19–21 added to `docs/BUILD_PLAN.md`, each marked "(auto-decided by orchestrator, review)" | implement | [AUTO] review |

## 5. What was implemented

| File | What it does |
|---|---|
| `docs/ui-design.md` (new, 546 lines) | Design for 7 customer and 6 admin screens. Each has purpose, requirement IDs, a 360 px wireframe, data shown, actions, and loading/empty/error states. Also covers the placeholder palette and fonts, breakpoints, shared components, the "Unavailable" treatment, a WCAG 2.2 AA checklist, and the gaps left for Phases 7 and 8 |
| `docs/diagrams/12-screen-flow.mmd` (new, 41 lines) | Mermaid diagram of customer and admin screen navigation, including error paths |
| `docs/stage-one-design-spec.md` (10 lines changed) | The empty "User Interface Design" section now has a short summary linking to `ui-design.md` and diagram 12 |
| `docs/BUILD_PLAN.md` | Phase 6 items ticked. Open questions 19–21 added. Phase 7 and 8 tasks added for the data gaps |

No backend or frontend code was changed.

## 6. Testing

**Commands run**

| Command | Result |
|---|---|
| `npx -y -p @mermaid-js/mermaid-cli mmdc -i docs/diagrams/12-screen-flow.mmd ...` | Rendered with no errors (test step) |
| `cd backend && .venv/Scripts/python.exe -m pytest -q --tb=short` | 365 passed, 1 skipped |
| `npm --prefix ../frontend test -- --silent` | 1 passed |

No new automated tests were added in this phase. It is a design phase, so its "tests" were a review of the design document against the requirements, the diagrams and the backend routes.

**Requirement → screen → result** (from the verification report)

| Requirement | Screen (section of `ui-design.md`) | Result |
|---|---|---|
| FR1, FR2, UC-1, UC-2 | QR landing (§5.1) | Covered |
| FR3, FR7, FR8, FR9, UC-5 | Menu (§5.2) | Covered |
| FR4, FR5, UC-3 | Item detail (§5.3) | Covered |
| FR6, UC-4 | Menu, item detail, basket ("Unavailable" treatment) | Covered |
| FR10, FR11, UC-6 | Item detail, basket | Covered |
| FR12, FR13, UC-7, UC-8 | Basket (§5.4) | Covered |
| FR14 | Basket (checkout disabled); checkout redirects to basket | Covered |
| FR15, FR16, UC-9 | Checkout (§5.5) | Covered |
| FR17, UC-10 | Checkout → Stripe hosted page → confirmation (§5.5–5.7) | Covered |
| FR18, UC-11, UC-12 | Admin login, item list, add/edit form (§7.1–7.3) | Covered |
| FR19, UC-13 | Delete confirmation dialog (§7.4) | Covered |
| UC-14 | Availability toggle on item list (§7.2) | Covered |
| FR20 | Confirmation (kitchen-pending note); Orders needing attention (§7.5) | Covered |
| UC-15 | None, by design (external POS) | Not applicable (D12) |
| NFR5 | Short QR → menu → basket → checkout path | Pass at design level |
| NFR6 | 360 px design, sticky action bar, consistent header | Pass at design level |
| NFR10 | Breakpoints at 600 and 1024 px | Pass at design level |

Contrast ratios in `ui-design.md` §2 are estimates. They are not measured and must be checked in Phase 9.

## 7. Errors and fixes

| Step | Failed command | Symptom | Cause | Fix |
|---|---|---|---|---|
| implement | `mmdc -i docs/diagrams/12-screen-flow.mmd ... -q` | Exit 127, `mmdc: command not found` | Mermaid CLI not installed globally | Tried `npx --no-install mmdc --version`, which also failed (exit 1). Step continued and reported WARN |
| test | `cd frontend && npm test -- --silent` | Exit 1, `cd: frontend: No such file or directory` | The shell's working directory stayed in `backend/` from the previous command | Ran `npm --prefix ../frontend test -- --silent`, which passed |
| test | (no failure) `npx -y -p @mermaid-js/mermaid-cli mmdc ...` | Diagram rendered | Used `npx -y -p` in the test step | Resolved the implement-step warning. Test SVG deleted afterwards |

Test-step inspection greps also returned exit 2 when some files did not match (`grep` with a missing file or no matches). These were read-only checks, not real failures, and the step carried on.

## 8. Permission denials / tooling problems

- **Permission denials:** none in any of the three steps.
- **Tooling:** Mermaid CLI (`mmdc`) was missing in the implement step. The test step installed nothing and used `npx -y -p`, which worked.
- **Shell state:** The persistent working directory caused the `cd frontend` failure above.

## 9. AI assistance

| Step | Prompt | Output | How it was checked or changed |
|---|---|---|---|
| 1. Readiness | [01-readiness.prompt.md](../../build-logs/phase-06/01-readiness.prompt.md) | [01-readiness.md](../../build-logs/phase-06/01-readiness.md) | Output mapped screens to endpoints and found 3 gaps and 1 conflict. No commit. The findings drove the implement step |
| 2. Implement | [02-implement.prompt.md](../../build-logs/phase-06/02-implement.prompt.md) | [02-implement.md](../../build-logs/phase-06/02-implement.md) | Output was WARN (diagram not rendered). The step fixed one wireframe line that implied a client-side total |
| 3. Test | [03-test.prompt.md](../../build-logs/phase-06/03-test.prompt.md) | [03-test.md](../../build-logs/phase-06/03-test.md) | Checked the design against backend routes and schemas. Added Phase 7/8 gaps to `BUILD_PLAN.md` and `ui-design.md` §9. Rendered the diagram |
| 4. Summary | [04-summary.prompt.md](../../build-logs/phase-06/04-summary.prompt.md) | This document | Written from the run log, step reports and git history only |

## 10. Outstanding issues and follow-ups

| Item | Owner phase | Notes |
|---|---|---|
| Rating submission endpoint (`POST /api/orders/{id}/ratings`) and `is_rated` on order lines | 7 | Open question 19. Needed for tap-to-rate |
| `table_number` on `OrderOut` | 7 | Optional. The page can use the session's table instead |
| Admin `categories` list in `GET /api/admin/menu-items` | 8 | Open question 20. Fallback is the 6 fixed codes |
| `table_number` on `UnresolvedPaymentOut` | 8 | Newly found. Add the field or remove it from the wireframe |
| Optional "Orders needing attention" page | 8 | D10 |
| Contrast ratios are estimates | 9 | Check with a contrast tool |
| NFRs checked at design level only | 9 | Re-check in the built app |
| Render `docs/diagrams/12-screen-flow.mmd` in a permanent setup | Tooling | `mmdc` not installed globally. Rendering depended on `npx` in the test step |
| Confirm the auto-decided items D1–D15 | Human review | See section 4 |
