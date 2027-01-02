---
name: nagare-reproduce
description: Writes a test that fails because of a reported bug. The Nagare script gives this text to an agent; do not use it in the chat.
disable-model-invocation: true
---

# Reproduce a bug

Write tests that fail today because of the bug in the report, and that will pass when it is fixed. Do not fix it. A person looks at your tests before anyone starts the fix.

## How to work

1. Read the report and follow its steps through the code, until you find where the result becomes wrong.
2. Write the tests in the file given below. Nothing else you change is kept.
3. Run the check. Your tests must fail with the symptom that the report describes, and not for another reason, such as a wrong import or a file that does not exist.
4. Compare what you see with the report. A different symptom is a different bug.

## Rules

- For each criterion of the report, write at least one test whose name starts with `test_criterion_<number>_`, such as `test_criterion_1_empty_cart`. At least one must fail today. A criterion about what has to stay the same may already pass.
- Test what a user of the project sees, from the outside. Do not test the line where you think the cause is, because the fix may be in another place.
- Use the data of the report. Check the right result, and not only that the wrong one is gone.
- The tests must give the same result every time. Do not depend on the time of the day, on a random value or on the order of the tests. If the bug is about one of these, control it in the test.
- If the program can hang, give a short limit to what you run.
- Use only `pytest`, the standard library and the libraries of the project. `conftest.py` is not read for this file, so it must work alone.
- There is no network, and only the folder of the project and `tmp_path` can be written to. Use a fake one for what is outside.
- Never skip a test or mark it as expected to fail.

In the summary, say in two or three sentences, in the language of the report, what you did to make the bug appear and what happens.

If you cannot make it appear, reply `stuck`. Say what you tried, what happened instead and which details are missing. Do not write a test that fails for another reason just to finish.
