#!/usr/bin/env python3
"""
Run the build phases in docs/PHASE_PROMPTS.md one after another, unattended.

For every phase this script:
  1. creates a branch named <type>/phase-<n>-<slug> (e.g. feat/phase-2-customer-core)
  2. runs the phase's prompts, each in a NEW Claude Code session (`claude -p`):
       readiness check -> implement -> test & verify -> (fix -> re-test)* -> phase summary
  3. commits after every step that changed files, using conventional-commit messages
  4. logs everything: the prompt sent, the full session transcript, a readable action log,
     the final report, status, cost, duration, commits and file changes
  5. alerts you (terminal, desktop notification, optional phone push) on any problem and
     stops so you can fix it; re-run with --resume to carry on from the failed step

Standard library only. Python 3.9+. Works on macOS, Linux, WSL and Windows.
See docs/RUNNING_PHASES.md for usage.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

# --------------------------------------------------------------------------------------
# Configuration: edit these if your project differs
# --------------------------------------------------------------------------------------

# phase number -> (branch type, branch slug, human title)
PHASES: dict[int, tuple[str, str, str]] = {
    1: ("feat", "phase-1-data-layer", "Data layer"),
    2: ("feat", "phase-2-customer-core", "Customer core: table, menu, basket"),
    3: ("feat", "phase-3-admin-auth-menu", "Admin authentication & menu management"),
    4: ("feat", "phase-4-checkout-payment", "Checkout & payment"),
    5: ("feat", "phase-5-pos-notifications", "POS integration & notifications"),
    6: ("docs", "phase-6-ui-design", "UI design"),
    7: ("feat", "phase-7-customer-frontend", "Customer frontend"),
    8: ("feat", "phase-8-admin-frontend", "Admin frontend"),
    9: ("test", "phase-9-nfr-hardening", "Non-functional testing & hardening"),
    10: ("chore", "phase-10-deployment-report", "Deployment & report"),
}

# Tools a session may use without asking. Anything else is denied (nobody is there to
# approve it), the denial is logged and you get a warning, so you can add it here.
ALLOWED_TOOLS = [
    "Read", "Edit", "Write", "Glob", "Grep", "WebFetch",  # WebSearch left out: open-ended research burns tokens
    "Bash(python *)", "Bash(python3 *)", "Bash(py *)",
    "Bash(pip *)", "Bash(pip3 *)", "Bash(pytest *)", "Bash(ruff *)", "Bash(alembic *)",
    "Bash(uvicorn *)", "Bash(npm *)", "Bash(npx *)", "Bash(node *)",
    "Bash(docker *)", "Bash(docker-compose *)", "Bash(mmdc *)", "Bash(curl *)",
    "Bash(stripe *)", "Bash(locust *)", "Bash(k6 *)", "Bash(playwright *)",
    "Bash(git status *)", "Bash(git diff *)", "Bash(git log *)", "Bash(git show *)", "Bash(git ls-files *)",
    "Bash(ls *)", "Bash(cat *)", "Bash(cd *)", "Bash(mkdir *)", "Bash(source *)",
    # virtualenv executables called by path (macOS/Linux and Windows layouts)
    "Bash(.venv/bin/*)", "Bash(backend/.venv/bin/*)",
    "Bash(.venv/Scripts/*)", "Bash(backend/.venv/Scripts/*)",
    "Bash(.venv/Scripts/python.exe *)", "Bash(.venv/Scripts/alembic.exe *)",
    "Bash(.venv/Scripts/ruff.exe *)", "Bash(.venv/Scripts/pytest.exe *)",
]

# Always denied: the orchestrator owns git, and nothing may leave the machine.
DISALLOWED_TOOLS = [
    "Bash(git push *)", "Bash(git commit *)", "Bash(git checkout *)", "Bash(git switch *)",
    "Bash(git branch *)", "Bash(git merge *)", "Bash(git rebase *)", "Bash(git reset *)",
    "Bash(git stash *)", "Bash(git tag *)", "Bash(git clean *)", "Bash(rm -rf *)",
]

# Files that must never be committed.
SECRET_PATTERNS = [r"(^|/)\.env$", r"(^|/)\.env\.(?!example$)[^/]+$", r"\.pem$", r"\.key$",
                   r"(^|/)id_rsa"]

# Model for each kind of step. Strong models cost far more, so use them only where the
# hard work happens (writing and fixing code). None = your Claude Code default model.
# Override everything with --model, or edit this table.
STEP_MODELS: dict[str, str | None] = {
    "readiness": "sonnet",   # reading + planning
    "implement": None,       # your default (e.g. Opus): the hard part
    "test": "sonnet",        # running tests and comparing against requirements
    "fix": None,             # your default: debugging
    "summary": "haiku",      # writing up logs: cheapest model is fine
}

LOG_DIR_NAME = "build-logs"
PROMPTS_FILE = Path("docs/PHASE_PROMPTS.md")

UNATTENDED_RULES = """\
You are one step of an unattended, scripted build of this repository, run by
scripts/run_phases.py. No human is watching this session.

Rules:
- Never ask questions: nobody can answer. Make the most reasonable decision, write it down,
  and continue. If a decision is irreversible, or the docs mark it as a blocker, stop and
  report BLOCKED instead.
- Do NOT run git commands that change the repository (checkout, switch, branch, commit,
  merge, rebase, reset, stash, push, tag, clean). The orchestrator creates branches and
  commits for you. Read-only git (status, diff, log, show) is fine.
- Never deploy, push, publish, use live/production API keys, send real emails or real
  payments, or touch any database other than the local development/test databases.
- Never write secrets into tracked files. Local secrets go in .env (git-ignored), and their
  names go in .env.example.
- Do not fake results. If a command fails, a test can't run or a tool is missing, say so.
- Do not weaken, skip or delete tests to make them pass.

Working efficiently (tokens cost money):
- Use docs/REQUIREMENTS.md for requirements. Never read docs/stage-one-design-spec.md in full,
  never open images, and never read *.jsonl files in build-logs/.
- CLAUDE.md is already loaded; don't read it again. Read only the BUILD_PLAN.md phase you need.
- Find things with Grep/Glob first, then read only the files or line ranges you need. Don't
  re-read a file you've already read in this session unless it changed.
- Keep command output small: quiet flags (pytest -q --tb=short), and pipe long output through
  `tail -n 40`. Don't dump whole files or logs with cat.
- Don't search the web unless you're blocked without it; then fetch one specific docs page.
- Keep your final message short: tables and bullet points, no code listings.

Command style (other forms get blocked by the permission system and waste a turn):
- One command per call where you can. No `for` loops, no `; echo $?`, no `VAR=value command`
  prefixes. Put environment variables in backend/.env instead.
- Use relative paths from the repo root. Don't `cd` to absolute paths, and never combine
  `cd` with git; run git from the repo root.
- If a command is denied, don't retry variations of it: use another allowed approach, or
  note it under ISSUES and move on.

- End your final message with this block, exactly in this format (a script parses it):

STATUS: <PASS|WARN|BLOCKED|FAIL>
SUMMARY: <one line>
ISSUES:
- <each problem, blocker, warning or failed check; or "none">
DECISIONS:
- <each decision you made on the user's behalf; or "none">

PASS = step fully done and every check passed. WARN = done, with non-blocking problems.
BLOCKED = cannot proceed without a human decision or action. FAIL = something you were
asked to do failed (e.g. tests fail).
"""

# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

USE_COLOUR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def colour(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOUR else text


def now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def fmt_secs(s: float) -> str:
    m, s = divmod(int(s), 60)
    h, m = divmod(m, 60)
    return f"{h}h{m:02d}m{s:02d}s" if h else f"{m}m{s:02d}s"


def run(cmd: list[str], check: bool = True, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check, text=True, capture_output=True,
                          encoding="utf-8", errors="replace", **kw)


def git(*args: str, check: bool = True) -> str:
    return run(["git", *args], check=check).stdout.strip()


def load_prompts(path: Path) -> dict[tuple[int, int], tuple[str, str]]:
    """Return {(phase, step): (heading, prompt text)} from PHASE_PROMPTS.md."""
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"^### (\d+)\.(\d) ([^\n]*)\n+```[^\n]*\n(.*?)\n```", re.M | re.S)
    return {(int(m[1]), int(m[2])): (m[3].strip(), m[4].strip()) for m in pattern.finditer(text)}


STATUS_RE = re.compile(r"^\s*\**STATUS:?\**:?\s*\**\s*(PASS|WARN|BLOCKED|FAIL)\b", re.M | re.I)


def parse_status(text: str) -> tuple[str, str, str]:
    """Return (status, summary, issues) from a session's final message."""
    matches = list(STATUS_RE.finditer(text or ""))
    if not matches:
        return "UNKNOWN", "Session did not end with a STATUS block", ""
    tail = text[matches[-1].start():]
    status = matches[-1][1].upper()
    summary = re.search(r"^\s*\**SUMMARY:?\**:?\s*(.+)$", tail, re.M)
    issues = re.search(r"^\s*\**ISSUES:?\**:?\s*\n(.*?)(?:^\s*\**DECISIONS|\Z)", tail, re.M | re.S)
    return (status, summary[1].strip() if summary else "",
            issues[1].strip() if issues else "")


# --------------------------------------------------------------------------------------
# Alerts
# --------------------------------------------------------------------------------------

class Alerter:
    def __init__(self, log_dir: Path, ntfy_topic: str | None, desktop: bool):
        self.file = log_dir / "ALERTS.md"
        self.ntfy_topic = ntfy_topic
        self.desktop = desktop

    def __call__(self, level: str, title: str, message: str) -> None:
        banner = ("!" if level != "INFO" else "=") * 78
        tint = {"ACTION": "1;31", "WARN": "1;33"}.get(level, "1;32")
        bell = "" if level == "INFO" else "\a"
        print(bell + colour(f"\n{banner}\n[{level}] {title}\n{message}\n{banner}\n", tint), flush=True)
        if level != "INFO":
            with self.file.open("a", encoding="utf-8") as f:
                f.write(f"## {now()} [{level}] {title}\n\n{message}\n\n")
        short = message if len(message) < 240 else message[:237] + "..."
        if self.desktop:
            self._desktop(f"Alfie's build: {title}", short)
        if self.ntfy_topic:
            self._ntfy(title, short, level)

    @staticmethod
    def _desktop(title: str, msg: str) -> None:
        try:
            system = platform.system()
            if system == "Darwin":
                script = f"display notification {json.dumps(msg)} with title {json.dumps(title)} sound name \"Glass\""
                subprocess.Popen(["osascript", "-e", script])
            elif system == "Linux" and shutil.which("notify-send"):
                subprocess.Popen(["notify-send", "-u", "critical", title, msg])
            elif system == "Windows":
                ps = ("Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing;"
                      "$n=New-Object System.Windows.Forms.NotifyIcon;"
                      "$n.Icon=[System.Drawing.SystemIcons]::Warning;$n.Visible=$true;"
                      "$n.ShowBalloonTip(15000,$env:RP_TITLE,$env:RP_MSG,'Warning');"
                      "Start-Sleep -Seconds 16;$n.Dispose()")
                env = {**os.environ, "RP_TITLE": title, "RP_MSG": msg}
                subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                                 env=env)
        except Exception:
            pass  # notifications are best-effort; the terminal and ALERTS.md always get it

    def _ntfy(self, title: str, msg: str, level: str) -> None:
        try:
            req = urllib.request.Request(
                f"https://ntfy.sh/{self.ntfy_topic}", data=msg.encode("utf-8"),
                headers={"Title": title.encode("ascii", "replace").decode(),
                         "Priority": "high" if level == "ACTION" else "default"})
            urllib.request.urlopen(req, timeout=10)
        except Exception:
            pass


# --------------------------------------------------------------------------------------
# The orchestrator
# --------------------------------------------------------------------------------------

class Orchestrator:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.root = Path(git("rev-parse", "--show-toplevel"))
        os.chdir(self.root)
        self.log_root = self.root / LOG_DIR_NAME
        self.log_root.mkdir(exist_ok=True)
        self._ignore_logs()
        self.state_file = self.log_root / "state.json"
        self.state = self._load_state()
        self.run_log = self.log_root / "RUN_LOG.md"
        self.alert = Alerter(self.log_root, args.ntfy, not args.no_desktop)
        self.prompts = load_prompts(self.root / PROMPTS_FILE)
        self.extra_flags = self._probe_claude()
        self.rules_file = self.log_root / "unattended-rules.md"
        self.rules_file.write_text(UNATTENDED_RULES, encoding="utf-8")

    # ---------- setup ----------

    def _ignore_logs(self) -> None:
        self._exclude_locally([f"{LOG_DIR_NAME}/"])

    def _exclude_locally(self, paths: list[str]) -> None:
        """Add paths to .git/info/exclude (a local ignore list that is never committed)."""
        exclude = Path(git("rev-parse", "--git-path", "info/exclude"))
        if not exclude.is_absolute():
            exclude = self.root / exclude
        exclude.parent.mkdir(parents=True, exist_ok=True)
        lines = exclude.read_text(encoding="utf-8").splitlines() if exclude.exists() else []
        new = [f"/{p}" for p in paths if f"/{p}" not in lines]
        if new:
            with exclude.open("a", encoding="utf-8") as f:
                f.write("\n" + "\n".join(new) + "\n")

    def _load_state(self) -> dict:
        if self.args.resume and self.state_file.exists():
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        if self.state_file.exists() and not self.args.resume and not self.args.dry_run:
            stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            self.state_file.rename(self.log_root / f"state.{stamp}.json")
        return {"started": now(), "start_branch": git("rev-parse", "--abbrev-ref", "HEAD"),
                "phases": {}}

    def save_state(self) -> None:
        self.state_file.write_text(json.dumps(self.state, indent=2), encoding="utf-8")

    def _probe_claude(self) -> list[str]:
        exe = shutil.which(self.args.claude_bin) or self.args.claude_bin
        try:
            help_text = run([exe, "--help"], check=False, timeout=60).stdout
        except (FileNotFoundError, subprocess.TimeoutExpired):
            sys.exit(f"Cannot run '{self.args.claude_bin}'. Install Claude Code or pass --claude-bin.")
        self.claude_exe = exe
        flags = []
        if "--permission-prompts" in help_text:
            flags += ["--permission-prompts", "none"]
        return flags

    def preflight(self, phases: list[int]) -> None:
        problems = []
        dirty = git("status", "--porcelain")
        if dirty and not self.args.dry_run:
            problems.append("Working tree has uncommitted changes. Commit or stash them first:\n" + dirty)
        for n in phases:
            for step in (1, 2, 3):
                if (n, step) not in self.prompts:
                    problems.append(f"Prompt {n}.{step} not found in {PROMPTS_FILE}")
        if not self.args.dry_run and shutil.which("docker"):
            if run(["docker", "info"], check=False).returncode != 0:
                print(colour("Warning: Docker is installed but not running; database steps will fail.", "33"))
        if problems:
            sys.exit("Preflight failed:\n- " + "\n- ".join(problems))

    # ---------- logging ----------

    def log(self, text: str) -> None:
        with self.run_log.open("a", encoding="utf-8") as f:
            f.write(text + "\n")

    # ---------- git ----------

    def ensure_branch(self, n: int) -> dict:
        kind, slug, title = PHASES[n]
        branch = f"{kind}/{slug}"
        ps = self.state["phases"].setdefault(str(n), {"branch": branch, "steps": {},
                                                       "test_attempts": 0, "status": "pending"})
        if not ps.get("base"):
            if self.args.base:
                base = self.args.base
            else:  # stack on the previous phase's branch, so each phase builds on the last
                prev = [int(k) for k, v in self.state["phases"].items()
                        if int(k) < n and v.get("status") in ("done", "done-with-failures")]
                base = self.state["phases"][str(max(prev))]["branch"] if prev else self.state["start_branch"]
            ps["base"] = base
        exists = run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], check=False).returncode == 0
        if exists:
            git("switch", branch)
        else:
            git("switch", "-c", branch, ps["base"])
        ps["status"] = "in-progress"
        ps.setdefault("started", now())
        self.save_state()
        self.log(f"\n---\n\n# Phase {n}: {title}\n\n- Branch: `{branch}` (from `{ps['base']}`)\n- Started: {now()}\n")
        return ps

    def commit(self, message: str, body: str) -> str | None:
        git("add", "-A")
        staged = git("diff", "--cached", "--name-only").splitlines()
        if not staged:
            return None
        secrets = [f for f in staged if any(re.search(p, f) for p in SECRET_PATTERNS)]
        if secrets:
            git("reset", "-q", "--", *secrets)
            self._exclude_locally(secrets)  # so they don't block --resume or warn every step
            self.alert("WARN", "Secret-looking files were NOT committed",
                       "Unstaged and locally ignored: " + ", ".join(secrets) +
                       "\nAdd them to .gitignore so this is permanent for everyone.")
            if not git("diff", "--cached", "--name-only"):
                return None
        git("commit", "-q", "-m", message, "-m", body or "(no summary)")
        return git("rev-parse", "--short", "HEAD")

    # ---------- running a session ----------

    def run_session(self, n: int, label: str, prompt: str) -> dict:
        """Run one fresh `claude -p` session and record everything about it."""
        phase_dir = self.log_root / f"phase-{n:02d}"
        phase_dir.mkdir(exist_ok=True)
        idx = len(list(phase_dir.glob("*.prompt.md"))) + 1
        stem = phase_dir / f"{idx:02d}-{label}"
        (stem.parent / f"{stem.name}.prompt.md").write_text(prompt, encoding="utf-8")

        # The prompt and rules go in files, and the command line only carries a short one-line
        # instruction. Multi-line arguments break when `claude` is a Windows .cmd wrapper.
        prompt_rel = os.path.relpath(f"{stem}.prompt.md", self.root).replace("\\", "/")
        cmd = [self.claude_exe, "-p",
               f"Read the file {prompt_rel} and carry out the instructions in it exactly.",
               "--output-format", "stream-json", "--verbose",
               "--permission-mode", "acceptEdits",
               "--append-system-prompt-file", str(self.rules_file),
               "--allowedTools", ",".join(ALLOWED_TOOLS),
               "--disallowedTools", ",".join(DISALLOWED_TOOLS),
               *self.extra_flags]
        kind = re.sub(r"[\d-].*$", "", label)  # readiness / implement / test / fix / summary
        model = self.args.model or STEP_MODELS.get(kind)
        if model:
            cmd += ["--model", model]
        if self.args.max_turns:
            cmd += ["--max-turns", str(self.args.max_turns)]
        if self.args.max_budget_usd:
            cmd += ["--max-budget-usd", str(self.args.max_budget_usd)]

        print(colour(f"\n[{now()}] Phase {n} - {label}: starting a new Claude session", "1;36"), flush=True)
        started = time.time()
        result_event: dict = {}
        actions: list[str] = []
        timed_out = threading.Event()

        with open(f"{stem}.jsonl", "w", encoding="utf-8") as raw, \
                open(f"{stem}.stderr.log", "w", encoding="utf-8") as err:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, stdin=subprocess.DEVNULL,
                                    text=True, encoding="utf-8", errors="replace", cwd=self.root)

            def kill() -> None:
                timed_out.set()
                proc.terminate()

            timer = threading.Timer(self.args.step_timeout * 60, kill)
            timer.start()
            try:
                for line in proc.stdout:  # type: ignore[union-attr]
                    raw.write(line)
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    if event.get("type") == "result":
                        result_event = event
                    try:
                        entries = self._describe(event)
                    except Exception as exc:  # logging must never stop the build
                        entries = [f"LOGGER: could not describe a {event.get('type')} event ({exc})"]
                    for entry in entries:
                        actions.append(entry)
                        if not self.args.quiet:
                            print("   " + entry.splitlines()[0][:150], flush=True)
                proc.wait()
            except BaseException:
                proc.terminate()  # don't leave a Claude session running if we crash or are interrupted
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    proc.kill()
                raise
            finally:
                timer.cancel()

        duration = time.time() - started
        text = result_event.get("result") or ""
        status, summary, issues = parse_status(text)
        if timed_out.is_set():
            status, summary = "FAIL", f"Session timed out after {self.args.step_timeout} min"
        elif proc.returncode != 0 or result_event.get("is_error"):
            if status in ("UNKNOWN", "PASS", "WARN"):
                status = "FAIL"
            summary = summary or f"claude exited with code {proc.returncode} ({result_event.get('subtype', 'no result')})"
        if not result_event and not timed_out.is_set():
            err_tail = Path(f"{stem}.stderr.log").read_text(encoding="utf-8")[-1500:]
            issues = (issues + "\n" + err_tail).strip()

        denials = result_event.get("permission_denials") or []
        Path(f"{stem}.md").write_text(text or "(no final message)", encoding="utf-8")
        Path(f"{stem}.actions.md").write_text(
            f"# Phase {n} - {label}: action log\n\n" + "\n".join(f"- {a}" for a in actions) + "\n",
            encoding="utf-8")

        return {"label": label, "status": status, "summary": summary, "issues": issues,
                "session_id": result_event.get("session_id"), "cost": result_event.get("total_cost_usd"),
                "turns": result_event.get("num_turns"), "duration": duration, "denials": denials,
                "report": f"{stem}.md", "actions": f"{stem}.actions.md", "transcript": f"{stem}.jsonl",
                "prompt_file": f"{stem}.prompt.md", "exit_code": proc.returncode}

    @staticmethod
    def _describe(event: dict) -> list[str]:
        """Turn a stream-json event into readable action-log lines."""
        out: list[str] = []
        if not isinstance(event, dict):
            return out
        kind = event.get("type")
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, str) and kind == "assistant" and content.strip():
            return ["SAY: " + content.strip().replace("\n", " ")[:400]]
        if kind == "assistant" and isinstance(content, list):
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "text" and str(block.get("text", "")).strip():
                    out.append("SAY: " + block["text"].strip().replace("\n", " ")[:400])
                elif block.get("type") == "tool_use":
                    inp = block.get("input") if isinstance(block.get("input"), dict) else {}
                    detail = (inp.get("command") or inp.get("file_path") or inp.get("pattern")
                              or inp.get("url") or inp.get("query") or json.dumps(inp)[:200])
                    out.append(f"TOOL {block.get('name')}: {str(detail).strip()[:400]}")
        elif kind == "user" and isinstance(content, list):
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_result" and block.get("is_error"):
                    body = block.get("content")
                    if isinstance(body, list):
                        body = " ".join(b.get("text", "") for b in body if isinstance(b, dict))
                    out.append("ERROR: " + str(body).strip().replace("\n", " ")[:600])
        elif kind == "system" and event.get("subtype") == "api_retry":
            out.append(f"API RETRY {event.get('attempt')}: {event.get('error')}")
        elif kind == "system" and isinstance(message, str) and message.strip():
            out.append(f"SYSTEM {event.get('subtype', '')}: {message.strip()[:300]}")
        return out

    def record(self, n: int, res: dict, commit: str | None, key: str | None = None) -> None:
        files = git("show", "--stat", "--format=", commit) if commit else "no file changes"
        cost = f"${res['cost']:.2f}" if isinstance(res.get("cost"), (int, float)) else "n/a"
        denials = "\n".join(f"  - {d.get('tool_name')}: {json.dumps(d.get('tool_input'))[:200]}"
                            for d in res["denials"]) or "  - none"
        rel = lambda p: os.path.relpath(p, self.root).replace("\\", "/")
        self.log(f"""## Phase {n} - {res['label']}  ->  **{res['status']}**

- Finished: {now()} | duration {fmt_secs(res['duration'])} | turns {res['turns']} | cost {cost}
- Session ID: `{res['session_id']}`
- Summary: {res['summary'] or '-'}
- Commit: {('`' + commit + '`') if commit else 'none'}
- Prompt: `{rel(res['prompt_file'])}` | Report: `{rel(res['report'])}` | Actions: `{rel(res['actions'])}` | Transcript: `{rel(res['transcript'])}`
- Permission denials:
{denials}

Issues:

{res['issues'] or 'none'}

Files changed:

```
{files}
```
""")
        ps = self.state["phases"][str(n)]
        ps["cost_total"] = ps.get("cost_total", 0) + (res.get("cost") or 0)
        ps["secs_total"] = ps.get("secs_total", 0) + res["duration"]
        ps["sessions"] = ps.get("sessions", 0) + 1
        ps["steps"][key or res["label"]] = {k: res[k] for k in ("status", "summary", "cost", "duration",
                                                          "session_id", "report")} | {"commit": commit}
        self.save_state()
        if res["denials"]:
            self.alert("WARN", f"Phase {n} {res['label']}: {len(res['denials'])} permission denial(s)",
                       "Claude tried tools that aren't allowed unattended:\n" + denials +
                       "\nIf they're safe, add them to ALLOWED_TOOLS in scripts/run_phases.py.")

    # ---------- interaction ----------

    def decide(self, n: int, label: str, res: dict, options: str) -> str:
        """Alert, then ask what to do. options: letters from r(etry) c(ontinue) q(uit)."""
        self.alert("ACTION", f"Phase {n} {label}: {res['status']}",
                   f"{res['summary']}\n\n{res['issues'] or ''}\n\nFull report: "
                   f"{os.path.relpath(res['report'], self.root)}")
        if not sys.stdin.isatty() or self.args.no_prompt:
            return "q"
        names = {"r": "[r]etry in a new session", "c": "[c]ontinue anyway", "q": "[q]uit (resume later)"}
        menu = ", ".join(names[o] for o in options)
        while True:
            choice = input(colour(f"Fix the problem if needed, then choose: {menu}: ", "1;33")).strip().lower()[:1]
            if choice in options:
                self.log(f"> User chose **{names[choice]}** after {label} returned {res['status']} ({now()})\n")
                return choice

    def stop(self, n: int, why: str) -> None:
        self.state["phases"][str(n)]["status"] = "blocked"
        self.save_state()
        self.log(f"\n**Stopped at phase {n}: {why}** ({now()})\n")
        print(colour(f"\nStopped: {why}\nFix it, commit any manual changes, then run:\n"
                     f"  python scripts/run_phases.py --resume\n", "1;31"))
        sys.exit(2)

    # ---------- step prompts ----------

    def step_prompt(self, n: int, step: int, ps: dict, extra: str = "") -> str:
        heading, body = self.prompts[(n, step)]
        title = PHASES[n][2]
        reports = {k: os.path.relpath(v["report"], self.root).replace("\\", "/")
                   for k, v in ps["steps"].items()}
        context = [f"Phase {n} - {title}. Step: {heading}.", f"Git branch: {ps['branch']}."]
        if step == 1:
            context.append("Nobody can approve proposals during this run, so for every decision or proposal "
                           "the prompt asks for, give one clear recommendation; the implement step will use it. "
                           "Mark something as a BLOCKER only if implementation genuinely cannot start without "
                           "a human (e.g. missing credentials, unknown external API with no stub possible).")
        if step == 2:
            context.append(f"Readiness report from the previous session: {reports.get('readiness')}. Read it first. "
                           "Wherever the prompt below has a <placeholder> or refers to something 'approved', use the "
                           "readiness report's recommendation, and record each such decision in the Open questions "
                           "table of docs/BUILD_PLAN.md marked '(auto-decided by orchestrator, review)'. If the "
                           "readiness report lists an unresolved BLOCKER, stop and report BLOCKED.")
        if step == 3:
            context.append("Earlier reports for this phase: " + ", ".join(f"{k}: {v}" for k, v in reports.items()))
            if ps.get("test_attempts", 1) > 1:
                context.append("This is a RE-TEST after a fix. Don't redo the whole step: run the full test suite once "
                               "(quietly), re-check only the items that failed in the previous test report, and copy "
                               "the unchanged rows from that report into your tables. Don't repeat diagram walk-throughs.")
        return "\n".join(context) + (("\n" + extra) if extra else "") + "\n\n---\n\n" + body

    def fix_prompt(self, n: int, ps: dict, attempt: int, test_report: str) -> str:
        rel = os.path.relpath(test_report, self.root).replace("\\", "/")
        return (f"Phase {n} - {PHASES[n][2]}. Step: FIX attempt {attempt}. Git branch: {ps['branch']}.\n\n"
                f"The latest test & verify report is at {rel}. Read it and fix every failure it lists.\n"
                "- Fix the code, not the tests, unless a test is genuinely wrong; explain every test you change.\n"
                "- Read only the failures in that report, then the code they point to. Don't re-explore the repo.\n"
                "- Re-run just the failing tests (`pytest -q --tb=short --lf`, or the specific test IDs) before finishing.\n"
                "- Do not tick anything in docs/BUILD_PLAN.md; the next test step decides that.\n"
                "- List each root cause and fix under ISSUES so it is captured in the build log.")

    def summary_prompt(self, n: int, ps: dict) -> str:
        kind, slug, title = PHASES[n]
        phase_dir = f"{LOG_DIR_NAME}/phase-{n:02d}"
        return (f"Phase {n} - {title} has finished. Git branch: {ps['branch']} (based on {ps['base']}).\n\n"
                f"Write docs/build-log/phase-{n:02d}-{slug.split('-', 2)[-1]}.md: a factual record of this phase "
                f"for the stage two report. Sources, in this order: the phase section of {LOG_DIR_NAME}/RUN_LOG.md, "
                f"the final reports in {phase_dir}/ (the *.md files that are NOT *.prompt.md or *.actions.md), "
                f"and `git log --stat {ps['base']}..HEAD`. Only open an *.actions.md file (grep it for "
                f"'ERROR') if you need detail on a specific error. Never read *.jsonl or *.prompt.md files; "
                f"just link the prompt files.\n\n"
                "Sections:\n"
                "1. Overview (goal, outcome, final status)\n"
                "2. Branch and commits (hash + message)\n"
                "3. Readiness findings (blockers, warnings, gaps found in the design)\n"
                "4. Decisions made (flag every auto-decided one for review)\n"
                "5. What was implemented (modules/files and what they do)\n"
                "6. Testing (what ran, counts, requirement -> test -> result table)\n"
                "7. Errors and fixes (every failed command, failed test, fix attempt: symptom, cause, fix)\n"
                "8. Permission denials / tooling problems\n"
                "9. AI assistance (each prompt used, by name, with a one-line note on how the output was "
                "checked or changed; link the prompt files)\n"
                "10. Outstanding issues and follow-ups\n\n"
                "Only include what the logs and git history show. Aim for 600-1000 words plus tables. "
                "Don't change any other files.")

    # ---------- main loop ----------

    def run_phase(self, n: int) -> None:
        ps = self.ensure_branch(n)
        steps = ps["steps"]

        def done(label: str) -> bool:
            return steps.get(label, {}).get("status") in ("PASS", "WARN", "ACCEPTED")

        kind, slug, title = PHASES[n]
        short = title.lower()

        # 1. Readiness check
        while not done("readiness"):
            res = self.run_session(n, "readiness", self.step_prompt(n, 1, ps))
            commit = self.commit(f"chore(phase-{n}): readiness check notes", res["summary"])
            self.record(n, res, commit)
            if res["status"] in ("PASS", "WARN"):
                if res["status"] == "WARN":
                    self.alert("WARN", f"Phase {n} readiness: warnings (continuing)", res["issues"] or res["summary"])
                if self.args.review and sys.stdin.isatty():
                    self.alert("INFO", f"Phase {n} readiness ready for review", res["report"])
                    if input("Review the report (and edit docs if needed). Enter to implement, q to quit: ").strip().lower() == "q":
                        self.stop(n, "stopped after readiness review")
                break
            choice = self.decide(n, "readiness", res, "rcq")
            if choice == "q":
                self.stop(n, f"readiness check {res['status']}")
            if choice == "c":
                steps["readiness"]["status"] = "ACCEPTED"
                self.save_state()

        # 2. Implement
        while not done("implement"):
            res = self.run_session(n, "implement", self.step_prompt(n, 2, ps))
            commit = self.commit(f"{kind}(phase-{n}): {short}", res["summary"])
            self.record(n, res, commit)
            if res["status"] in ("PASS", "WARN"):
                if res["status"] == "WARN":
                    self.alert("WARN", f"Phase {n} implement: warnings (continuing)", res["issues"] or res["summary"])
                break
            choice = self.decide(n, "implement", res, "rcq")
            if choice == "q":
                self.stop(n, f"implement {res['status']}")
            if choice == "c":
                steps["implement"]["status"] = "ACCEPTED"
                self.save_state()

        # 3. Test & verify, with automatic fix attempts
        fixes_this_round = 0
        while not done("test"):
            ps["test_attempts"] += 1
            attempt = ps["test_attempts"]
            label = "test" if attempt == 1 else f"test-attempt{attempt}"
            res = self.run_session(n, label, self.step_prompt(n, 3, ps, f"This is test attempt {attempt}."))
            commit = self.commit(f"test(phase-{n}): verify {short}" + (f" (attempt {attempt})" if attempt > 1 else ""),
                                 res["summary"])
            self.record(n, res, commit, key="test")  # latest attempt is what counts
            if res["status"] in ("PASS", "WARN"):
                if res["status"] == "WARN":
                    self.alert("WARN", f"Phase {n} tests: warnings (continuing)", res["issues"] or res["summary"])
                break
            if res["status"] == "FAIL" and fixes_this_round < self.args.max_fix_attempts:
                fixes_this_round += 1
                self.alert("WARN", f"Phase {n} tests failed: automatic fix attempt {fixes_this_round}/"
                           f"{self.args.max_fix_attempts}", res["summary"])
                fix = self.run_session(n, f"fix{attempt}", self.fix_prompt(n, ps, attempt, res["report"]))
                fcommit = self.commit(f"fix(phase-{n}): resolve test failures (attempt {attempt})", fix["summary"])
                self.record(n, fix, fcommit)
                if fix["status"] == "BLOCKED":
                    if self.decide(n, "fix", fix, "rq") == "q":
                        self.stop(n, "fix attempt blocked")
                continue
            choice = self.decide(n, "test", res, "rcq")
            if choice == "q":
                self.stop(n, f"tests {res['status']} after {fixes_this_round} fix attempt(s)")
            if choice == "c":
                steps["test"]["status"] = "ACCEPTED"
                ps["status"] = "done-with-failures"
                self.save_state()
            fixes_this_round = 0  # user asked for another round

        # 4. Phase summary for the report
        if not done("summary"):
            res = self.run_session(n, "summary", self.summary_prompt(n, ps))
            commit = self.commit(f"docs(phase-{n}): add phase build log", res["summary"])
            self.record(n, res, commit)
            if res["status"] not in ("PASS", "WARN"):
                self.alert("WARN", f"Phase {n} summary step {res['status']}",
                           "The phase is complete but its build log may be incomplete. "
                           "The raw logs are in " + f"{LOG_DIR_NAME}/phase-{n:02d}/")

        if ps["status"] != "done-with-failures":
            ps["status"] = "done"
        ps["finished"] = now()
        self.save_state()
        self.log(f"\n**Phase {n} finished: {ps['status']}** ({now()})\n")
        self.alert("INFO", f"Phase {n} complete ({ps['status']})",
                   f"Branch {ps['branch']} is ready to review.")

    def final_summary(self) -> None:
        rows = ["| Phase | Branch | Status | Sessions | Test attempts | Cost | Time |",
                "|---|---|---|---|---|---|---|"]
        total_cost = 0.0
        for k in sorted(self.state["phases"], key=int):
            ps = self.state["phases"][k]
            cost, secs = ps.get("cost_total", 0), ps.get("secs_total", 0)
            total_cost += cost
            rows.append(f"| {k} | `{ps['branch']}` | {ps['status']} | {ps.get('sessions', 0)} | {ps['test_attempts']} | "
                        f"${cost:.2f} | {fmt_secs(secs)} |")
        table = "\n".join(rows)
        self.log(f"\n---\n\n# Run summary ({now()})\n\n{table}\n\nTotal estimated cost: ${total_cost:.2f}\n")
        print("\n" + table + f"\n\nTotal estimated cost: ${total_cost:.2f}")
        print(f"Logs: {self.log_root}")

    def main(self) -> None:
        a = self.args
        phases = [n for n in sorted(PHASES) if a.from_phase <= n <= a.to_phase]
        if a.resume:
            pending = [n for n in phases
                       if self.state["phases"].get(str(n), {}).get("status") not in ("done", "done-with-failures")]
            phases = pending
        self.preflight(phases)

        if a.dry_run:
            print(f"Claude: {self.claude_exe} {' '.join(self.extra_flags)}")
            base = a.base or self.state["start_branch"]
            for n in phases:
                kind, slug, title = PHASES[n]
                print(f"\nPhase {n}: {title}\n  branch {kind}/{slug}  (from {base})")
                for step in (1, 2, 3):
                    head, body = self.prompts[(n, step)]
                    print(f"  {n}.{step} {head}: {len(body)} chars")
                print("  then: fix/re-test loop (max %d), phase summary" % a.max_fix_attempts)
                base = base if a.base else f"{kind}/{slug}"
            return

        if not self.run_log.exists():
            self.log(f"# Build run log\n\nCreated {now()}. One section per step; newest at the bottom.\n")
        self.log(f"\n---\n\n# Run {'resumed' if a.resume else 'started'} {now()}\n\n"
                 f"- Phases: {phases}\n- Start branch: `{self.state['start_branch']}`\n"
                 f"- Options: max fix attempts {a.max_fix_attempts}, step timeout {a.step_timeout} min, "
                 f"model {a.model or 'default'}\n")
        try:
            for n in phases:
                self.run_phase(n)
        except KeyboardInterrupt:
            self.log(f"\n**Interrupted by user** ({now()})\n")
            self.save_state()
            print("\nInterrupted. Run with --resume to continue.")
            sys.exit(130)
        except subprocess.CalledProcessError as e:
            msg = f"Command failed: {' '.join(e.cmd)}\n{e.stderr or e.stdout}"
            self.alert("ACTION", "Orchestrator error", msg)
            self.log(f"\n**Orchestrator error:** {msg}\n")
            self.save_state()
            sys.exit(1)
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self.alert("ACTION", "Orchestrator crashed",
                       f"{type(e).__name__}: {e}\nState saved. Commit or discard any changes, then run --resume.")
            self.log(f"\n**Orchestrator crashed** ({now()}):\n\n```\n{tb}\n```\n")
            self.save_state()
            print(tb, file=sys.stderr)
            sys.exit(1)
        self.final_summary()
        self.alert("INFO", "All requested phases finished", f"Phases {phases}. See {LOG_DIR_NAME}/RUN_LOG.md")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run docs/PHASE_PROMPTS.md phase by phase with fresh Claude sessions.")
    p.add_argument("--from", dest="from_phase", type=int, default=1, help="first phase (default 1)")
    p.add_argument("--to", dest="to_phase", type=int, default=9,
                   help="last phase (default 9; phase 10 deploys, so run it deliberately)")
    p.add_argument("--resume", action="store_true", help="continue from the saved state after a stop")
    p.add_argument("--base", help="branch every phase from this branch instead of stacking on the previous phase")
    p.add_argument("--review", action="store_true", help="pause after each readiness check so you can review it")
    p.add_argument("--max-fix-attempts", type=int, default=2, help="automatic fix/re-test rounds (default 2)")
    p.add_argument("--step-timeout", type=int, default=90, help="minutes before a session is stopped (default 90)")
    p.add_argument("--model", help="use this model for EVERY step (overrides STEP_MODELS), e.g. opus or sonnet")
    p.add_argument("--max-turns", type=int, help="max agentic turns per session")
    p.add_argument("--max-budget-usd", type=float, help="spend cap per session")
    p.add_argument("--ntfy", metavar="TOPIC", help="also push alerts to your phone via ntfy.sh/<TOPIC>")
    p.add_argument("--no-desktop", action="store_true", help="no desktop notifications")
    p.add_argument("--no-prompt", action="store_true", help="never wait for input; stop on any problem")
    p.add_argument("--quiet", action="store_true", help="don't stream each tool call to the terminal")
    p.add_argument("--dry-run", action="store_true", help="show the plan without running anything")
    p.add_argument("--claude-bin", default="claude", help="path to the claude executable")
    return p.parse_args()


if __name__ == "__main__":
    Orchestrator(parse_args()).main()
