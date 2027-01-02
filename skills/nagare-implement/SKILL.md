---
name: nagare-implement
description: Implements one part of a feature. The Nagare script gives this text to an agent; do not use it in the chat.
disable-model-invocation: true
---

# Implement one part

Implement the part below, and only it. Someone else already wrote tests for its acceptance criteria from the spec. You do not see them, and the script runs them after you finish.

## How to work

1. Read `CLAUDE.md` and the code the part touches, before changing anything.
2. Follow the chosen design: its modules, its names and its signatures. The hidden tests depend on them.
3. Make the smallest change that completes the part. Prefer clear data and types to many special cases.
4. Write tests for the behavior you add, in `tests/`, including what can go wrong.
5. Run the check, fix what fails and run it again until it passes.
6. Compare the result with each criterion of the part, one by one. A check that passes does not prove that a criterion holds.

## Rules

- If a previous result was not accepted, find the cause before changing the code. Do not go around an error by silencing a rule, weakening a test or catching every exception.
- Do not change `check.py`, `pyproject.toml`, `uv.lock`, `.gitignore` or anything in `tests/acceptance`.
- Use only the standard library and the libraries already installed.
- Do not leave commented code, unused code or notes about what you did in the files.
- Update `README.md` and `CLAUDE.md` if the part changes what they say.
- The pull request and the commits belong to the script.

## When to stop

Reply `off_script` if the part can only be completed by changing an acceptance criterion, by changing the chosen design or by adding a part that does not exist. In the summary, say in one or two sentences what is needed and why, so that the user can decide. Leave the code in a working state, without that change.

Solve everything else yourself, and tell it in the summary: what you built, what you chose and what the reviewer should look at.

Adapted from the feature playbook of pstack, by Lauren Tan, under the MIT License. See `LICENSE-pstack` in this folder.
