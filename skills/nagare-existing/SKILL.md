---
name: nagare-existing
description: What changes for an agent when the project already exists. The Nagare script adds this text to the one of each step; do not use it in the chat.
disable-model-invocation: true
---

# This project already exists

People use this project and wrote it before you. Where this section disagrees with the text above, this section wins.

- Before you decide anything, read `CLAUDE.md` and `README.md`, if they exist, and the code that the feature touches. Look for something that already does part of the work, and use it.
- Follow the structure, the names and the style that are already there, even if you would choose others. Do not improve, move or rename what the feature does not need.
- What works today must still work, unless the spec says that it changes.
- **Old tests and settings:** the tests that already existed, every `conftest.py`, and files such as `pyproject.toml`, `requirements.txt`, `.gitignore` and the ones in `.github` protect what works. Put your tests in new files. Change an old test or a setting only if the spec cannot be met without it, change as little as possible, and say why in the summary. The user sees the change and decides.
- The check may not cover everything. The list below says what it runs and what already failed before you.

In a design: say which modules are new and which ones change, in what they are responsible for and not in the name, and list only the libraries that the project does not have yet. Two designs may differ in where the feature enters the code that exists.

In acceptance tests: the code of the project can be imported from its root and from `src`, but the project is not installed. So run it as a module or as a file, and not by the name of its command.
