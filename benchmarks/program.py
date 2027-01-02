"""What every exam uses to run the program it examines. It is copied beside the exam."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def command(file: str, *arguments: str) -> list[str]:
    return [sys.executable, str(ROOT / file), *arguments]


def run(folder: Path, file: str, *arguments: str) -> tuple[int, str, str]:
    """Run the program as the user would. Return its code, its output and its errors."""
    done = subprocess.run(
        command(file, *arguments),
        cwd=folder,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        timeout=20,
        check=False,
    )
    return done.returncode, done.stdout.strip(), done.stderr.strip()
