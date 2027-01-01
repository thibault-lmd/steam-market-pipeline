"""Daily job: collects the prices, then updates the website. Logs to logs/daily.log."""

import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
LOG_PATH = ROOT / "logs" / "daily.log"
DATA_FILE = "docs/data.json"

# Never open a login window: the job runs alone.
ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "PYTHONIOENCODING": "utf-8"}


def log(message: str) -> None:
    LOG_PATH.parent.mkdir(exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as file:
        file.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}\n")


def command(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    """Run a command from the project folder, without opening a window."""
    result = subprocess.run(
        args, cwd=ROOT, env=ENV, capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} failed: {(result.stderr or result.stdout).strip()[-500:]}")
    return result


def open_docker() -> bool:
    """Open Docker Desktop if it is closed. Return True if we opened it."""
    if command("docker", "info", check=False).returncode == 0:
        return False
    # Just after a reboot, Docker may already be starting.
    if "starting" in command("docker", "desktop", "status", check=False).stdout.lower():
        return False

    log("opening Docker")
    command("docker", "desktop", "start", "--timeout", "300", check=False)
    return True


def close_docker() -> None:
    result = command("docker", "desktop", "stop", "--timeout", "120", check=False)
    log("Docker closed" if result.returncode == 0 else "could not close Docker")


def start_database() -> None:
    """Start the database. Docker can take a few minutes after a reboot."""
    for _ in range(10):
        if command("docker", "compose", "up", "-d", "--wait", check=False).returncode == 0:
            return
        time.sleep(30)
    raise RuntimeError("Docker is not running")


def publish() -> None:
    """Commit and push data.json, and nothing else."""
    if command("git", "branch", "--show-current").stdout.strip() != "main":
        raise RuntimeError("not on main, website not updated")

    command("git", "fetch", "origin", "main")
    # Never push commits that the user has not pushed yet.
    if command("git", "rev-list", "origin/main..HEAD").stdout.strip():
        raise RuntimeError("some commits are not pushed yet, website not updated")

    if command("git", "diff", "--quiet", "HEAD", "--", DATA_FILE, check=False).returncode == 0:
        log("website already up to date")
        return

    if command("git", "rev-list", "HEAD..origin/main").stdout.strip():
        raise RuntimeError("GitHub has newer commits, run git pull")

    command("git", "commit", "--only", DATA_FILE, "-m", "Update prices")
    command("git", "push", "origin", "main")
    log("website updated")


def main() -> None:
    log("start")
    opened = False
    try:
        opened = open_docker()
        start_database()
        output = command(sys.executable, "-m", "steam_pipeline.run").stdout
        log(output.strip().splitlines()[-1])
        command(sys.executable, "export_site.py")
        publish()
    except Exception as e:
        log(f"ERROR {e}")
        raise SystemExit(1)
    finally:
        # Leave Docker as we found it.
        if opened:
            close_docker()


if __name__ == "__main__":
    main()
