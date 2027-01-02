---
name: nagare-base
description: Sets up the minimal project that the parts of a feature will fill. The Nagare script gives this text to an agent; do not use it in the chat.
disable-model-invocation: true
---

# Base

Set up the smallest project in which the chosen design can be built. Do not implement the feature: each part of it comes later, in its own pull request.

The script already wrote `check.py`, `pyproject.toml`, `uv.lock` and `.gitignore`, and installed the libraries. Do not change these files or anything in `tests/acceptance`: a change there is undone and the work is refused.

## What to create

1. The modules of the chosen design, with the names it gives. Put in each one a docstring that says what it is responsible for, and the signatures of its main functions, with types. A body that is not written yet only has `raise NotImplementedError`.
2. `tests/test_base.py`, with one small test that imports the modules. Do not create other test files, even if the design names them: each part brings its own.
3. `README.md`: what the project does, and how to run the check, which is `uv sync` and then `uv run python -P check.py`.
4. `CLAUDE.md`, in less than 40 lines, for the agents that come later: what the project is, what each module is responsible for, how to run the check, which files cannot change, and where tests go. Tests of the code go in `tests/`. The ones in `tests/acceptance` belong to the script.

## Rules

- Follow the design. Do not add modules, settings or layers that it does not have.
- Modules go in the root of the project, unless the design says another place.
- Use only the standard library and the libraries of the design. Nothing else can be installed.
- If a file already exists, continue from it.
- Write the texts in the language of the spec, and the code in English, unless the spec says otherwise.
- Run the check before you finish.
