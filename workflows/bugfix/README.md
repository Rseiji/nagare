# The bugfix workflow

It fixes one bug in a Python project that already exists on GitHub, from a card of the board to the merge. First the bug has to appear in a test. Only then does someone fix it.

It studies the project and protects its old tests in the same way as [`add-feature`](../add_feature/README.md).

## The flow

🙋 is where it stops and waits for you. 🔍 is where [another agent looks for mistakes](../new_feature/README.md#the-verification-of-the-documents), with a copy of the project, and it can also stop there to ask you.

```
 Card
      ↓
 Study the project
   installs it and finds which checks pass today
      ↓
 Bug report ── 🔍 the chat corrects it
      ↓ ───────────────────────── 🙋 you approve it
      ↓
 An agent writes a test that shows the bug
      ↓
 Does it fail, twice, in the same way?
      no → the agent corrects it (up to 2 times)
           still no → 🙋 you give more details (up to 2 times)
                      still no → it ends, and the card says what was tried
      ↓ yes
 The test and its error ───────── 🙋 you confirm that this is the bug
      ↓
 An agent finds the cause and fixes it
      ↓
 Did an old test or a setting change?
      yes ─────────────────────── 🙋 you accept or refuse
      ↓
 The script checks the test of the bug and everything that
 worked before (up to 2 corrections)
      ↓
 Pull request, with the cause ─── 🙋 you merge it
      ↓
 Final check, in what you merged
      ↓
 Card in Done, with a comment of what it used
```

There is one pull request, to the main branch, without designs and without parts. If a fix needs them, it is a feature: use `add-feature`.

## Who does what

| Step | Who | What happens |
| :- | :- | :- |
| Study the project | Script | Copies it, installs it and finds how to check it |
| Verify the report | Agent | Looks for mistakes in it, also in what it says about the code. The chat corrects them |
| Approve the report | You | Nothing is written anywhere before this |
| Reproduce the bug | Agent | Writes one file of tests. Anything else it changes is thrown away |
| | Script | Runs the tests twice. At least one has to fail, always the same ones |
| Confirm the bug | You | See the test and its error, before any time is spent on a fix |
| Fix the bug | Another call of an agent | Explains the cause and removes it. It sees the test, but cannot change it |
| Check the fix | Script | Runs the test of the bug, the old tests and the style |
| Review the fix | You | The pull request explains the cause. Up to three rounds of changes |
| Final check and finish | Script | Checks the project after the merge, moves the card to Done, and comments in it the tokens, an estimate in dollars and the models of the whole run |

The test of the bug stays in the project, so the same bug cannot come back without a check failing.

## The report

It has five sections, and the script refuses it if one is missing: what happens, how to reproduce, what must stay the same, the acceptance criteria, and the environment and limits. The criteria say what should happen. The chat interviews you to write it, with [`skills/nagare-bug-report`](../../skills/nagare-bug-report/SKILL.md).

## Weak points

- The weak points of [the verification](../new_feature/README.md#weak-points) are the same. It reads the report, and does not try to reproduce the bug.
- The dollars in the cards are an estimate of Claude Code. With a subscription, they are not what you pay. A call that passed the time limit records no usage, so the real use can be higher.
- A run that ends before the finish, also when the bug cannot be reproduced, leaves no comment of what it used.
- A bug that needs the network, a database, another system or another version of Python may not appear here. Then the run ends without a fix.
- A bug that happens only sometimes is refused when the two runs give different results.
- The script sees that a test fails, not that it fails because of the right bug. That is why you confirm it.
- The cause is written by the agent that made the fix. Nobody checks it, except you in the pull request.
- Who fixes sees the test, so it could write code that only serves that case. The other criteria and the review are what protects you.
- If the cause is in a library or in another service, the agent can only go around it or stop.
- The weak points of the study are the same as in [`add-feature`](../add_feature/README.md#weak-points).
- Nothing checks that this drawing still matches the code.

## The files

- `workflow.py`: the steps and their order.
- [`skills/nagare-reproduce`](../../skills/nagare-reproduce/SKILL.md) and [`skills/nagare-fix`](../../skills/nagare-fix/SKILL.md): the instructions of the agents. They also receive [`skills/nagare-existing`](../../skills/nagare-existing/SKILL.md).

To run it:

```bash
nagare start RSE-70 --spec report.md --workflow bugfix --repository my-tool
```
