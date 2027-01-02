---
name: nagare-acceptance
description: Writes the acceptance tests of one part before it is implemented. The Nagare script gives this text to an agent; do not use it in the chat.
disable-model-invocation: true
---

# Acceptance tests

Write the tests that prove the acceptance criteria of one part. The part was not implemented yet, and whoever implements it will not see your tests. So test only what the spec and the design promise.

## Rules

- Write one file, with the name given below. Nothing else you create is used.
- For each criterion of the part, write at least one test whose name starts with `test_criterion_<number>_`, such as `test_criterion_2_missing_file`. Use the number the criterion has in the spec.
- Test from the outside, as a user would: run the command, or call the main functions with the names and the signatures that the design and the code already give. Never test an internal detail or a name you made up.
- Check the exact result the criterion promises, and nothing more. If the spec leaves something open, such as the exit code, do not test it.
- If a criterion has an example, use it. Then add another case, so that returning a fixed answer does not pass.
- Use only `pytest`, the standard library and the libraries of the project. `conftest.py` is not read, so the file must work alone. To run the project as a command, use `sys.executable`. The current folder is the root of the project.
- There is no network, and only the folder of the project and `tmp_path` can be written to.
- Never skip a test or mark it as expected to fail.

You cannot run the tests. Read them again before you finish.

If a criterion cannot be tested from what the spec and the design say, reply `stuck` and say what is missing.
