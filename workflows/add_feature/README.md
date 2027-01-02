# The add-feature workflow

It adds one feature to a Python project that already exists on GitHub, from a card of the board to the last merge. Nagare does not need to have created the project.

It uses most steps of [`new-feature`](../new_feature/README.md). What changes is the beginning, and the care with what already works.

## The flow

🙋 is where it stops and waits for you. 🔍 is where [another agent looks for mistakes](../new_feature/README.md#the-verification-of-the-documents), with a copy of the project, and it can also stop there to ask you. 🔀 is where the script merges, or you with `git.mergeParts` off. ★ is what `new-feature` does not have. ◆ is only with [the branch of the feature](../new_feature/README.md#the-branch-of-the-feature), which is on by default.

```
 Card
      ↓
 Study the project ★
   copies it to this machine, installs it
   and finds which checks pass today
      ↓
 Spec ── 🔍 the chat corrects it
      ↓
 Spec + how it will be checked ─ 🙋 you approve both
      ↓
 Two designs, made by an agent
 that read the code ★ ── 🔍 their author corrects them
      ↓ ──────────────────────── 🙋 you choose one
 Create the branch of the feature ◆
      ↓
 Split into parts ── 🔍 its author corrects it
      ↓
 Each part becomes a subtask in the board
      ↓
 ┌─ For each part, one at a time ──────────────────┐
 │  an agent writes the tests                      │
 │      ↓                                          │
 │  another builds it, without seeing them         │
 │      ↓                                          │
 │  did an old test or a setting change? ★         │
 │      yes ───────────── 🙋 you accept or refuse  │
 │      ↓                                          │
 │  the script checks it, with the old tests too ★ │
 │  (up to 2 corrections)                          │
 │      ↓                                          │
 │  pull request 🔀                                │
 │      ↓                                          │
 │  comment in its card, with what it used         │
 └─────────────────────────────────────────────────┘
      ↓
 Final check of every criterion and every old test
      ↓
 One pull request with the whole feature ◆ ── 🙋 you merge it in main
      ↓
 The same check, in main ◆
      ↓
 Card in Done, with a comment of what everything used
```

The main branch is the default one of the project, whatever its name is. There is no base and no new repository. The first pull request already has a part of the feature.

## Who does what

| Step | Who | What happens |
| :- | :- | :- |
| Read the card | Script | Keeps the title and the original request |
| Study the project | Script | Copies it, installs it and finds how to check it |
| Verify the spec | Agent | Looks for mistakes in it, also in what it says about the code. The chat corrects them |
| Approve the spec | You | You also see how the work will be checked. Nothing is written anywhere before this |
| Save the spec | Script | Writes the approved spec in the card |
| Design | Agent | Reads the code, proposes two designs and recommends one |
| Verify the design | Another agent | Looks for mistakes in both designs. Who wrote them corrects them |
| Choose the design | You | Pick one, or ask for other options |
| Save the design | Script | Writes your choice in the card |
| Create the branch of the feature | Script | Creates it on GitHub, from the main branch |
| Split the feature | Agent | Gives every criterion to exactly one part. The script gives the level |
| Verify the split | Another agent | Looks for mistakes in the parts. Who split the feature corrects them |
| Save the parts | Script | Creates a subtask in the board for each part |
| Tests of a part | Agent | Writes at least one test for each criterion of the part |
| Build a part | Another agent | Builds it, without seeing those tests |
| Check a part | Script | Asks you if an old test or a setting changed. Then it runs the old tests, the new ones and the style |
| Merge a part | Script | Opens the pull request and merges it in the branch of the feature |
| Final check | Script | Checks every criterion and every old test, with all the parts together |
| Review the feature | You | One pull request with everything. You review it, ask for changes or merge it |
| Check the main branch | Script | Does the final check again, in the main branch |
| Finish | Script | Moves the card to Done and comments what everything used |

## How it finds the check

Nobody has to say how the project is checked. The script runs these on the code before any change, without network, and keeps only what passes:

| Check | When it is tried |
| :- | :- |
| `ruff format` and `ruff check` | The project has settings for ruff |
| `mypy` | The project has settings for mypy |
| The old tests, with `pytest` | Always. It also runs tests made with `unittest` |

What already fails is left out, so the agent is not blamed for it. If only some old tests fail, only those are left out. You see the whole list before you approve the spec, and you can end the run there to fix the project first.

The libraries come from `uv.lock`, from `pyproject.toml` or from `requirements.txt`. If the design needs a new one, the script adds it to the same place.

## Old tests and settings

These files protect what already works, so an agent cannot change them without you:

- every test that already existed, and every `conftest.py`, even a new one;
- the settings, such as `pyproject.toml`, `requirements.txt` and `.gitignore`;
- what is in `.github`.

When one of them changes, the flow stops before the check and shows the difference. You can accept it, refuse it with a note, or end the run. What you accept is only that exact change: if the agent changes more, you are asked again. The pull request lists these files. New tests in new files need no approval.

## When it does not go as planned

It is the same as in [`new-feature`](../new_feature/README.md#when-it-does-not-go-as-planned): two corrections, the work that goes beyond the spec, three rounds of changes in each pull request, and the same limits. The [comments with what it used](../new_feature/README.md#what-it-used) are the same too.

The script refuses a project that is not in Python, that is archived, where you cannot write, or whose libraries it cannot read.

## Weak points

- The weak points of [the verification](../new_feature/README.md#weak-points) are the same. Here it also reads the code, so it costs more.
- If the main branch changes during a long feature, the last pull request can have conflicts, and you solve them on GitHub. The script does not bring the changes of the main branch to the branch of the feature.
- The problems with the other work of the main branch only appear after the last merge, when the script checks it. The CI of the project, if it has one, can find them before.
- The CI of the project may only run in pull requests to the main branch. Then it runs for the whole feature, and not for each part. When it does run for a part, the script does not wait for it before the merge.
- The dollars in the cards are an estimate of Claude Code. With a subscription, they are not what you pay. A call that passed the time limit records no usage, so the real use can be higher.
- It is only as safe as the old tests. In a project with few tests, the feature can break something and nobody notices.
- The check has no network and no database, so the old tests that need them are left out.
- The project uses the Python 3.12 of this machine. One that needs another version may not install.
- Packages that run their own code to install are refused, and so are the libraries that only Poetry or `setup.py` know.
- The project itself is not installed, only found from its root and from `src`. A test that runs its command by name, or a code in another folder, fails.
- Other tools are not found, such as flake8, black, tox or a `Makefile`. The CI of the project can fail on GitHub after the check passed here.
- The script finds the check once, at the start. If you merge other work during the run, a failure may come from it.
- A change outside the protected files can also break what nobody tests. You only see it in the pull request.
- If the repository is public, its pull requests are public too. The question about the spec says so.
- The agents read the code of the project as it is. A text in it could try to give them orders, and what limits them is the isolation.
- Nothing checks that this drawing still matches the code.

## The files

- `workflow.py`: what changes from `new-feature`.
- `existing_python.py`: installs the project, finds its check and says which files need your approval.
- [`skills/nagare-existing`](../../skills/nagare-existing/SKILL.md): what every agent receives besides the instructions of its step.

To run it:

```bash
nagare start RSE-60 --spec spec.md --workflow add-feature --repository my-tool
```

`--repository` also accepts `owner/my-tool`, for a repository that is not in your own account.
