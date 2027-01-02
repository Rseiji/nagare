# The bugfix workflow

It fixes one bug in a Python project that already exists on GitHub, from a card of the board to the merge. First the bug has to appear in a test. Only then does someone fix it.

It studies the project and protects its old tests in the same way as [`add-feature`](../add_feature/README.md).

## The flow

🙋 is where it stops and waits for you.

```
 Card
      ↓
 Study the project
   installs it and finds which checks pass today
      ↓
 Bug report ───────────────────── 🙋 you approve it, and choose
      ↓                              a normal fix or a hotfix
 Create develop, if there is none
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
 Only in a hotfix:
   pull request to develop ────── 🙋 you merge it
   and the same check there
      ↓
 Card in Done, with a comment of what it used
```

There are no designs and no parts. If a fix needs them, it is a feature: use `add-feature`.

## Who does what

| Step | Who | What happens |
| :- | :- | :- |
| Study the project | Script | Copies it, installs it and finds how to check it |
| Approve the report | You | Nothing is written anywhere before this. You also choose where the fix goes |
| Prepare the branches | Script | Creates `develop` if the project does not have it |
| Reproduce the bug | Agent | Writes one file of tests. Anything else it changes is thrown away |
| | Script | Runs the tests twice. At least one has to fail, always the same ones |
| Confirm the bug | You | See the test and its error, before any time is spent on a fix |
| Fix the bug | Another call of an agent | Explains the cause and removes it. It sees the test, but cannot change it |
| Check the fix | Script | Runs the test of the bug, the old tests and the style |
| Review the fix | You | The pull request explains the cause. Up to three rounds of changes |
| Final check | Script | Checks the project after the merge |
| Take a hotfix to `develop` | You | The script opens the second pull request, you merge it, and the script checks `develop` |
| Finish | Script | Moves the card to Done, and comments in it the tokens, an estimate in dollars and the models of the whole run |

The test of the bug stays in the project, so the same bug cannot come back without a check failing.

## Normal fix or hotfix

You choose in the question about the report. `develop` and the main branch are found as in [`add-feature`](../add_feature/README.md#the-branches).

| Answer | Branch | Pull requests | When |
| :- | :- | :- | :- |
| `approve` | `fix/<run>`, from `develop` | One, to `develop` | The normal one. The fix reaches `main` with the next release |
| `hotfix` | `hotfix/<run>`, from `main` | One to `main`, and then one to `develop` | It cannot wait for a release |

In a hotfix, the script studies the project again in `main`, because other checks may pass there, and shows what it found. The second pull request takes what is in `main` after the first merge, from the branch `hotfix/<run>-develop`. Merge it with "Create a merge commit", for the same reason as [a release](../new_feature/README.md#the-branches). The card is only Done after both merges.

A run that studied the project before this change has no choice, and its pull request goes to the main branch.

## The report

It has five sections, and the script refuses it if one is missing: what happens, how to reproduce, what must stay the same, the acceptance criteria, and the environment and limits. The criteria say what should happen. The chat interviews you to write it, with [`skills/nagare-bug-report`](../../skills/nagare-bug-report/SKILL.md).

## Weak points

- A normal fix ends in `develop`, and this workflow does not open a release. It waits for the release of the next feature, or for one that you make.
- A hotfix has one more merge for you to approve. If `develop` and `main` are very different, or an earlier release was squashed, the second pull request can have conflicts, and you solve them on GitHub.
- If you take the hotfix to `develop` by yourself before the script does, there is nothing left to merge. GitHub refuses the second pull request, and the run stays in that step.
- In a hotfix, the list of checks that you approve is the one of `develop`. The one of `main` comes after, and nobody asks you again.
- The script alone does not stop a push to `main` or `develop` made outside it. For that, GitHub has to protect the branches.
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
