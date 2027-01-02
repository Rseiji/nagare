import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "nagare.py"


@pytest.fixture
def nagare(tmp_path):
    """Call the command as a user would, from another folder."""
    (tmp_path / "spec.md").write_text("Say hello.")

    def call(*arguments):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )

    return call


def start(nagare, card="RSE-1"):
    return nagare("start", card, "--spec", "spec.md", "--workflow", "example")


def test_the_example_from_start_to_finish(nagare):
    assert "Created rse-1-1" in start(nagare).stdout
    asked = nagare("run")
    assert "Say hello." in asked.stdout
    assert "nagare answer rse-1-1 approve" in asked.stdout
    assert nagare("answer", "rse-1-1", "approve").returncode == 0

    one_step = nagare("next")
    assert "👤 Approve the spec: you decide whether the work starts" in one_step.stdout
    assert "✅ Approve the spec\n" in one_step.stdout
    assert f"🤖 rse-1-1: ready\n   {'█' * 5}{'░' * 15}  step 2 of 4\n" in one_step.stdout

    finished = nagare("run")
    assert finished.returncode == 0
    assert finished.stdout.count("🤖 Implement:") == 2
    assert "❌ Verify did not pass: The fake test failed" in finished.stdout
    assert "rse-1-1: done" in finished.stdout
    assert "rse-1-1  done" in nagare("status").stdout


def test_rejecting_the_spec_ends_the_run(nagare):
    start(nagare)
    nagare("run")
    nagare("answer", "rse-1-1", "reject", "--note", "too big")
    ended = nagare("run")
    assert "rse-1-1: stopped" in ended.stdout
    assert "Message: too big" in ended.stdout


def test_mistakes_get_a_short_message(nagare):
    assert "no unfinished run" in nagare("next").stderr
    start(nagare)
    assert "unfinished run" in start(nagare).stderr
    assert "not waiting" in nagare("answer", "rse-1-1", "approve").stderr
    start(nagare, "RSE-2")
    unclear = nagare("run")
    assert unclear.returncode == 1
    assert "Say which run: rse-1-1, rse-2-1" in unclear.stderr
    missing = nagare("start", "RSE-3", "--spec", "no.md", "--workflow", "example")
    assert "cannot be read" in missing.stderr
    assert "Traceback" not in missing.stderr
