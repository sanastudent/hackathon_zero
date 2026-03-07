"""
Twitter Orchestrator for Gold Tier AI Employee — Phase 9.

Monitors Needs_Action/ for twitter_*.md content request files and automatically
invokes the twitter_poster skill (Mode 1 - Draft) via Claude Code CLI subprocess.

Ralph Wiggum Loop:
  - After each Claude attempt, verify output exists in Plans/ or Done/
  - If not verified, re-attempt with previous attempt output injected as context
  - Max 5 iterations (configurable); on exhaustion → escalate to Needs_Action/errors/

Logging: Logs/orchestrator.log
  Format: YYYY-MM-DD HH:MM:SS | ORCHESTRATOR | filename | action | detail

Run:
    python .claude/orchestrator.py

Environment:
    ORCHESTRATOR_MAX_ITERATIONS    - Max retry attempts per file (default: 5)
    ORCHESTRATOR_TIMEOUT           - Claude subprocess timeout seconds (default: 120)
    ORCHESTRATOR_IDLE_LOG_INTERVAL - Seconds between idle heartbeat log entries (default: 60)
"""

import logging
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

# ---------------------------------------------------------------------------
# Paths & .env loading  (identical pattern to twitter_watcher.py)
# ---------------------------------------------------------------------------
_SCRIPT_DIR = Path(__file__).parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
_ENV_FILE = _PROJECT_ROOT / ".env"

if _ENV_FILE.exists():
    with open(_ENV_FILE, encoding="utf-8") as _ef:
        for _raw in _ef:
            _line = _raw.strip()
            if not _line or _line.startswith("#"):
                continue
            _eq = _line.find("=")
            if _eq < 1:
                continue
            _k = _line[:_eq].strip()
            _v = _line[_eq + 1:].strip().strip('"').strip("'").split(" #")[0].strip()
            if _k and _k not in os.environ:
                os.environ[_k] = _v

MAX_ITERATIONS = int(os.environ.get("ORCHESTRATOR_MAX_ITERATIONS", "5"))
CLAUDE_TIMEOUT = int(os.environ.get("ORCHESTRATOR_TIMEOUT", "120"))
IDLE_LOG_INTERVAL = int(os.environ.get("ORCHESTRATOR_IDLE_LOG_INTERVAL", "60"))

NEEDS_ACTION_DIR = _PROJECT_ROOT / "Needs_Action"
PLANS_DIR = _PROJECT_ROOT / "Plans"
DONE_DIR = _PROJECT_ROOT / "Done"
ERRORS_DIR = NEEDS_ACTION_DIR / "errors"
ORCH_LOG_FILE = _PROJECT_ROOT / "Logs" / "orchestrator.log"

for _d in [NEEDS_ACTION_DIR, PLANS_DIR, DONE_DIR, ERRORS_DIR, ORCH_LOG_FILE.parent]:
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [orchestrator] %(levelname)s %(message)s",
)
_logger = logging.getLogger("orchestrator")


# ---------------------------------------------------------------------------
# Orchestrator audit log
# ---------------------------------------------------------------------------
def _log_orch(filename: str, action: str, detail: str = "") -> None:
    """Append a structured entry to Logs/orchestrator.log."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    parts = [ts, "ORCHESTRATOR", filename, action]
    if detail:
        parts.append(detail)
    line = " | ".join(parts)
    try:
        with open(ORCH_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as exc:
        _logger.warning("Could not write to orchestrator.log: %s", exc)
    _logger.info("%s", line)


# ---------------------------------------------------------------------------
# Completion verification — deduplication guard
# ---------------------------------------------------------------------------
def _verify_completion(filepath: Path) -> bool:
    """
    Returns True if an output file for this request already exists in Plans/ or Done/.
    Used both as a dedup guard on startup and as the Ralph Wiggum loop check.
    """
    stem = filepath.stem  # e.g. "twitter_product_launch"

    # Exact name match in Plans/
    if (PLANS_DIR / filepath.name).exists():
        return True
    # Stem-based match in Plans/ (catches minor name variations)
    if any(PLANS_DIR.glob(f"{stem}*")):
        return True
    # Done/ match (file was processed all the way to published)
    if any(DONE_DIR.glob(f"*{stem}*")):
        return True
    return False


# ---------------------------------------------------------------------------
# Claude subprocess spawn (T038, T041)
# ---------------------------------------------------------------------------
def _spawn_claude(filepath: Path, iteration: int, prev_output: str = "") -> tuple:
    """
    Invoke Claude Code CLI to process a Twitter content request via twitter_poster skill.

    Prompt format (Mode 1 - Draft):
        "Please process Needs_Action/twitter_foo.md using the twitter_poster skill
         (Mode 1 - Draft). Read the file, generate a tweet draft, and save it to
         Plans/twitter_foo.md."

    On re-attempts (iteration > 1), the previous attempt's output is appended as context
    so Claude can understand what went wrong and adjust — this is the Ralph Wiggum
    re-injection strategy (research.md Decision 10).
    """
    try:
        rel_path = filepath.relative_to(_PROJECT_ROOT)
    except ValueError:
        rel_path = filepath

    base_prompt = (
        f"Please process {rel_path} using the twitter_poster_playwright skill (Mode 1 - Draft). "
        f"Read the file, generate a tweet draft, and save it to Plans/{filepath.name}."
    )

    if iteration > 1 and prev_output:
        # Truncate to 500 chars to keep prompt manageable
        excerpt = prev_output[:500].strip()
        prompt = (
            f"{base_prompt} "
            f"Previous attempt (iteration {iteration - 1}) output was: {excerpt}"
        )
    else:
        prompt = base_prompt

    _log_orch(filepath.name, f"ATTEMPT_{iteration}", "spawned")
    _logger.info("Spawning Claude (iteration %d/%d): %s", iteration, MAX_ITERATIONS, filepath.name)

    try:
        result = subprocess.run(
            ["claude", "-p", prompt],
            capture_output=True,
            text=True,
            timeout=CLAUDE_TIMEOUT,
            cwd=str(_PROJECT_ROOT),
        )
        _log_orch(filepath.name, f"ATTEMPT_{iteration}", f"returncode:{result.returncode}")
        return result.returncode, result.stdout, result.stderr

    except subprocess.TimeoutExpired:
        _log_orch(filepath.name, f"ATTEMPT_{iteration}", f"timeout:{CLAUDE_TIMEOUT}s")
        _logger.warning(
            "Claude timed out after %ds on iteration %d for %s",
            CLAUDE_TIMEOUT, iteration, filepath.name,
        )
        return -1, "", "timeout"

    except FileNotFoundError:
        _log_orch(filepath.name, f"ATTEMPT_{iteration}", "error:claude_not_found")
        _logger.error(
            "'claude' command not found — is Claude Code CLI installed and in PATH?"
        )
        return -2, "", "claude_not_found"


# ---------------------------------------------------------------------------
# Escalation (T040)
# ---------------------------------------------------------------------------
def _escalate(filepath: Path, attempts: int) -> None:
    """
    Move a failed content request to Needs_Action/errors/ after MAX_ITERATIONS failures.
    Appends an error summary block to the file for human review.
    """
    # Append error summary before moving
    try:
        error_block = (
            f"\n\n---\n## Orchestrator Escalation\n\n"
            f"- **Escalated at**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"- **Reason**: Max retries exceeded ({attempts}/{MAX_ITERATIONS} attempts)\n"
            f"- **Action required**: Review file content and retry manually\n"
            f"  1. Fix the content in this file\n"
            f"  2. Move it back to Needs_Action/ (remove from errors/)\n"
            f"  3. Orchestrator will detect it as a new file and start fresh\n"
        )
        with open(filepath, "a", encoding="utf-8") as f:
            f.write(error_block)
    except OSError as exc:
        _logger.warning("Could not append error summary to %s: %s", filepath.name, exc)

    dest = ERRORS_DIR / filepath.name
    try:
        shutil.move(str(filepath), str(dest))
        _log_orch(filepath.name, "MAX_RETRIES_EXCEEDED", "escalated_to:errors/")
        _logger.warning(
            "Escalated %s → Needs_Action/errors/ after %d failed attempts",
            filepath.name, attempts,
        )
    except OSError as exc:
        _log_orch(filepath.name, "ESCALATION_FAILED", f"error:{exc}")
        _logger.error("Could not move %s to errors/: %s", filepath.name, exc)


# ---------------------------------------------------------------------------
# Ralph Wiggum Loop — process one file with up to MAX_ITERATIONS attempts (T039)
# ---------------------------------------------------------------------------
def _process_file(filepath: Path) -> None:
    """
    Process a Twitter content request file using the Ralph Wiggum Loop.

    Each iteration:
      1. Spawn Claude subprocess with the twitter_poster skill prompt
      2. Wait briefly for the filesystem to settle
      3. Verify completion (Plans/ or Done/ has an output file)
      4. If verified → log COMPLETE and return
      5. If not → re-inject with previous output and try again

    After MAX_ITERATIONS failures → escalate to Needs_Action/errors/.
    """
    filename = filepath.name

    # Guard: skip mention files (handled by twitter_watcher.py)
    if filename.startswith("twitter_mention_"):
        _log_orch(filename, "SKIPPED", "mention_file_ignored")
        return

    # Guard: skip files already inside errors/ (e.g. if path resolves there)
    try:
        filepath.relative_to(ERRORS_DIR)
        _log_orch(filename, "SKIPPED", "already_in_errors")
        return
    except ValueError:
        pass

    # Dedup guard: skip if output already exists from a previous run
    if _verify_completion(filepath):
        _log_orch(filename, "SKIPPED", "already_in_plans_or_done")
        _logger.info("Skipping %s — output already exists in Plans/ or Done/", filename)
        return

    _log_orch(filename, "PROCESSING_START", f"max_iterations:{MAX_ITERATIONS}")

    prev_output = ""
    for iteration in range(1, MAX_ITERATIONS + 1):

        returncode, stdout, stderr = _spawn_claude(filepath, iteration, prev_output)
        prev_output = stdout or stderr or ""

        # Give the filesystem a moment to settle before verifying
        time.sleep(2)

        if _verify_completion(filepath):
            _log_orch(filename, "VERIFIED", f"iteration:{iteration}")
            _log_orch(filename, "COMPLETE", f"total_iterations:{iteration}")
            _logger.info("SUCCESS %s verified on iteration %d", filename, iteration)
            return

        if iteration < MAX_ITERATIONS:
            _log_orch(filename, f"NOT_VERIFIED_{iteration}", "retrying")
        else:
            _log_orch(filename, f"NOT_VERIFIED_{iteration}", "escalating")

    # All iterations exhausted
    _escalate(filepath, MAX_ITERATIONS)


# ---------------------------------------------------------------------------
# Watchdog event handler (T037)
# ---------------------------------------------------------------------------
_file_queue: queue.Queue = queue.Queue()


class _TwitterRequestHandler(FileSystemEventHandler):
    """
    Watch Needs_Action/ for new twitter_*.md content request files.
    Fires on_created events → enqueues paths for the worker thread.
    Skips mention files and subdirectory files (errors/, processed/).
    """

    def on_created(self, event):
        if event.is_directory:
            return
        path = Path(event.src_path)
        # Only direct children of Needs_Action/ (not errors/, processed/, etc.)
        if path.parent != NEEDS_ACTION_DIR:
            return
        if not (path.name.startswith("twitter_") and path.name.endswith(".md")):
            return
        if path.name.startswith("twitter_mention_"):
            return
        _log_orch(path.name, "DETECTED", "queued")
        _file_queue.put(path)
        _log_orch("orchestrator", "QUEUE_SIZE", f"count:{_file_queue.qsize()}")


# ---------------------------------------------------------------------------
# Worker thread: process files from the queue sequentially (T042)
# ---------------------------------------------------------------------------
def _worker() -> None:
    """Background worker — pulls files from the queue and runs the Ralph Wiggum Loop."""
    while True:
        try:
            filepath = _file_queue.get(timeout=1)
            try:
                _process_file(filepath)
            except Exception as exc:
                _log_orch(filepath.name, "ERROR", f"exception:{exc}")
                _logger.error(
                    "Unexpected error processing %s: %s", filepath.name, exc, exc_info=True
                )
            finally:
                _file_queue.task_done()
        except queue.Empty:
            continue


# ---------------------------------------------------------------------------
# Main entry point (T036, T042)
# ---------------------------------------------------------------------------
def main() -> None:
    _log_orch("orchestrator", "STARTED", f"monitoring:{NEEDS_ACTION_DIR}")
    _logger.info(
        "Twitter Orchestrator started | Watching: %s | Max iterations: %d | "
        "Claude timeout: %ds | Idle log: every %ds",
        NEEDS_ACTION_DIR, MAX_ITERATIONS, CLAUDE_TIMEOUT, IDLE_LOG_INTERVAL,
    )

    # Start background worker thread
    worker_thread = threading.Thread(target=_worker, daemon=True, name="orch-worker")
    worker_thread.start()
    _logger.info("Worker thread started")

    # Start watchdog filesystem observer
    event_handler = _TwitterRequestHandler()
    observer = Observer()
    observer.schedule(event_handler, str(NEEDS_ACTION_DIR), recursive=False)
    observer.start()
    _logger.info("Watchdog observer started. Waiting for twitter_*.md files in %s ...", NEEDS_ACTION_DIR)

    _last_idle_log = time.time()

    try:
        while True:
            now = time.time()
            if _file_queue.empty() and (now - _last_idle_log) >= IDLE_LOG_INTERVAL:
                _log_orch("orchestrator", "IDLE", "waiting")
                _last_idle_log = now
            time.sleep(5)

    except KeyboardInterrupt:
        _log_orch("orchestrator", "STOPPED", "user_interrupt")
        _logger.info("Orchestrator stopped by user")
    finally:
        observer.stop()
        observer.join()
        _logger.info("Twitter Orchestrator shut down cleanly.")


if __name__ == "__main__":
    main()
