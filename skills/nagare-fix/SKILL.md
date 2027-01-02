---
name: nagare-fix
description: Finds the cause of a bug that was reproduced, and fixes it. The Nagare script gives this text to an agent; do not use it in the chat.
disable-model-invocation: true
---

# Fix a bug

Find the cause of the bug below and fix it. There are already tests that fail because of it.

## How to work

1. Read the tests that fail and follow the code from what they call to the wrong result.
2. Find the cause before you change anything: the place where something right becomes wrong, and why. If you have more than one idea, look for what in the code proves one and rules out the others.
3. Look for the same mistake in other places that use the same code.
4. Make the smallest change that removes the cause.
5. Run the check, fix what fails and run it again until it passes.

## Rules

- Fix the cause and not the symptom. Do not catch an error to hide it, do not treat the data of the test as a special case, and do not correct the result after it is already wrong.
- Do not change the tests that show the bug. A change there is undone.
- If a case near the bug has no test, add it in a new file, with the other tests of the project.
- Do not improve, rename or move what the fix does not need.
- If a previous result was not accepted, look for the cause again instead of adding to the last attempt.
- Do not leave commented code or notes about the bug in the files.
- The pull request and the commits belong to the script.

## What to give

- **cause:** what was wrong and why it gave that result, in two to four sentences, with the file and the function. Write in the language of the report, for someone who does not know the code.
- **summary:** what you changed, and what the reviewer should look at.

If the bug can only be fixed by changing what the report promises, or needs something that is not in the project, reply `stuck` and say what the user has to decide.
