# Running the build phases automatically

`scripts/run_phases.py` works through `docs/PHASE_PROMPTS.md` phase by phase. Each prompt runs in a **new Claude Code session** (`claude -p`), and each phase gets its own branch. It commits after every step, logs everything, and alerts you and stops whenever something needs you.

## Before you start

- Phase 0 is done and committed, and `git status` is clean.
- Claude Code is installed and logged in (`claude --version` works).
- Docker is running (Phase 1 onwards needs Postgres).
- Python 3.9+.

Check what it will do without running anything:

```bash
python scripts/run_phases.py --dry-run
```

## Run it

```bash
python scripts/run_phases.py                 # phases 1-9
python scripts/run_phases.py --review        # also pause after every readiness check
python scripts/run_phases.py --from 4 --to 5 # just some phases
python scripts/run_phases.py --resume        # carry on after a stop
```

Phase 10 (deployment) is excluded by default, because it needs you. Run it on purpose with `--from 10 --to 10`. Even then, the sessions are forbidden from deploying, pushing or using live keys, so they report those parts as BLOCKED for you to do by hand.

Useful options: `--model opus` (one model for every step; see Keeping costs down), `--max-fix-attempts 3`, `--step-timeout 120` (minutes), `--max-budget-usd 5` (per session), `--ntfy <topic>` (phone alerts, see below), `--quiet` (don't stream tool calls), `--no-prompt` (never wait for input; just stop).

## What happens in each phase

| Step | New session? | Commit (if files changed) |
|---|---|---|
| Create branch `<type>/phase-<n>-<name>` | — | — |
| Readiness check (`n.1`) | yes | `chore(phase-n): readiness check notes` |
| Implement (`n.2`): uses the readiness report's recommendations | yes | `feat(phase-n): …` (or `docs`/`test`/`chore`, per phase type) |
| Test & verify (`n.3`) | yes | `test(phase-n): verify …` |
| If tests fail: fix, then re-test (up to `--max-fix-attempts`, default 2) | yes, each one | `fix(phase-n): resolve test failures (attempt k)` |
| Phase summary → `docs/build-log/phase-NN-<name>.md` | yes | `docs(phase-n): add phase build log` |

**Branches:**

| Phase | Branch |
|---|---|
| 1 | `feat/phase-1-data-layer` |
| 2 | `feat/phase-2-customer-core` |
| 3 | `feat/phase-3-admin-auth-menu` |
| 4 | `feat/phase-4-checkout-payment` |
| 5 | `feat/phase-5-pos-notifications` |
| 6 | `docs/phase-6-ui-design` |
| 7 | `feat/phase-7-customer-frontend` |
| 8 | `feat/phase-8-admin-frontend` |
| 9 | `test/phase-9-nfr-hardening` |
| 10 | `chore/phase-10-deployment-report` |

The names and types are set in `PHASES` at the top of the script.

Each branch starts from the previous phase's branch, because every phase builds on the last. Nothing is pushed or merged for you. Review each branch and open a PR or merge into `main` in order. If you'd rather merge each phase before starting the next, run one phase at a time with `--base main`.

Each session ends with a parsed block: `STATUS: PASS | WARN | BLOCKED | FAIL`, a summary, issues and the decisions it made.

## When you're alerted

| Level | When | What the script does |
|---|---|---|
| **ACTION** | A step is BLOCKED or FAILs (including tests still failing after the automatic fixes), a session errors or times out, or a git command fails | Alerts you, then asks: **[r]etry** the step in a new session, **[c]ontinue** anyway, or **[q]uit**. With `--no-prompt`, or no terminal, it quits. |
| **WARN** | A step finishes with warnings, tests fail and an auto-fix starts, Claude was denied a tool, or a secret-looking file was kept out of a commit | Alerts you and keeps going |
| **INFO** | A phase completes, or the run finishes | Notifies you |

Alerts go to the terminal (with a bell), a desktop notification (macOS, Linux with `notify-send`, Windows) and `build-logs/ALERTS.md`.

**On your phone:** install the free ntfy app, subscribe to a hard-to-guess topic name, and run with `--ntfy that-topic-name`.

**After a stop:** fix the problem. For example, answer the open question in `BUILD_PLAN.md`, start Docker, or add a tool to `ALLOWED_TOOLS`. Commit any manual changes, then run `--resume`. It picks up at the step that stopped.

## The logs (for reporting each phase)

Everything goes in `build-logs/`. It's ignored by git locally, so it never ends up in a commit.

```
build-logs/
  RUN_LOG.md            every step, in order: status, summary, issues, timings, cost, session ID,
                        commit, files changed, permission denials, plus your retry/continue/quit choices
  ALERTS.md             every warning and action-needed alert
  state.json            progress, used by --resume
  unattended-rules.md   the rules added to every session's system prompt
  phase-01/
    01-readiness.prompt.md   exact prompt sent (for the AI-assistance section of the report)
    01-readiness.md          the session's final report
    01-readiness.actions.md  readable list of every message, tool call and error
    01-readiness.jsonl       full raw transcript
    01-readiness.stderr.log
    02-implement.*  03-test.*  04-fix1.*  05-test-attempt2.*  06-summary.*
```

The committed write-up for each phase is `docs/build-log/phase-NN-<name>.md`. It covers decisions (with auto-decided ones flagged), what was built, tests and requirement coverage, every error and how it was fixed, tooling problems, the prompts used and follow-ups. It's written from the logs above and the git history, and it's the place to start when writing the stage two report.

## Keeping costs down

The runner is set up to use as little of your usage limit as it can:

- **A model for each step**, set in `STEP_MODELS` at the top of the script:

  | Step | Model |
  |---|---|
  | Readiness check | Sonnet |
  | Implement | Your default model |
  | Test | Sonnet |
  | Fix | Your default model |
  | Phase summary | Haiku |

  `--model X` overrides the table for every step. To spend the least, set your default model to Sonnet as well.
- **`docs/REQUIREMENTS.md`:** sessions read this instead of the 84 KB design spec. It's about a quarter of the size: just the requirement tables, client answers and data dictionary.
- **Brief outputs:** every prompt asks for short, table-based reports with no code listings, quiet test runs (`pytest -q --tb=short`), and only the files the readiness report names.
- **Cheaper re-tests:** after a fix, the re-test only re-checks what failed, and the fix session re-runs only the failing tests (`--lf`).
- **Small log sources for the summary:** the summary step reads the run log and final reports, never the full transcripts.
- **No web searching:** WebSearch isn't allowed. Sessions can still fetch a specific docs page.
- **Fewer wasted turns:** sessions are told to use simple, single commands, because chained commands, `for` loops and `VAR=x cmd` prefixes get denied and then retried.

**If you hit a usage limit mid-run:** the session fails, you get an ACTION alert and the script stops. Wait for your limit to reset, commit or discard any half-finished changes, then run `--resume`. `--max-budget-usd` caps spend per session if you use an API key.

## Safety settings

The sessions run with `acceptEdits` and an allowlist of commands: Python/pip/pytest/ruff/alembic, npm/npx/node, docker, mmdc, curl, stripe, locust/k6/playwright, and read-only git. Anything else is denied and reported. Git commands that change the repo, `git push` and `rm -rf` are always denied, because the script itself does all branching and committing. Files like `.env`, `*.pem` and `*.key` are never committed.

**If you see a lot of permission-denial warnings:** read them in `ALERTS.md` and add the safe ones to `ALLOWED_TOOLS`.
