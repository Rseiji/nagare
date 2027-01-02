# The new-feature workflow

It builds one feature in a new repository, from a card of the board to the last merge. A script follows the steps in a fixed order. Agents only do the work inside a step, and you make the decisions.

## The flow

🙋 is where it stops and waits for you.

```
 Card
      ↓
 Spec ─────────────────── 🙋 you approve it
      ↓
 Two designs ──────────── 🙋 you choose one
      ↓
 Private repository, with develop + base of the project
      ↓
 Pull request of the base 🙋 you merge it in develop
      ↓
 Split into parts (each one is a subtask in the board)
      ↓
 ┌─ For each part, one at a time ──────────────┐
 │  an agent writes the tests                  │
 │      ↓                                      │
 │  another builds it, without seeing them     │
 │      ↓                                      │
 │  the script checks it (up to 2 corrections) │
 │      ↓                                      │
 │  pull request ───── 🙋 you merge it         │
 │                        in develop           │
 │      ↓                                      │
 │  comment in its card, with what it used     │
 └─────────────────────────────────────────────┘
      ↓
 Final check of every criterion, in develop
      ↓
 Pull request of the release ── 🙋 you merge it in main
      ↓
 Card in Done, with a comment of what everything used
```

## Who does what

| Step | Who | What happens |
| :- | :- | :- |
| Read the card | Script | Keeps the title and the original request |
| Approve the spec | You | Nothing is written anywhere before this |
| Save the spec | Script | Writes the approved spec in the card |
| Design | Agent | Proposes two designs and recommends one. It cannot edit files |
| Choose the design | You | Pick one, or ask for other options |
| Save the design | Script | Writes your choice in the card |
| Create the repository | Script | Creates it, private, with the branch `develop`, and installs only the libraries of the design |
| Build the base | Agent | Sets up the minimal project, without the feature |
| Check the base | Script | Runs style, types and tests |
| Review the base | You | The script opens the pull request, and you merge it |
| Split the feature | Agent | Gives every criterion to exactly one part, and says what each part touches. The script gives the level |
| Save the parts | Script | Creates a subtask in the board for each part |
| Tests of a part | Agent | Writes at least one test for each criterion of the part |
| Build a part | Another agent | Builds it, without seeing those tests |
| Check a part | Script | Runs style, types, all the tests and the criteria |
| Review a part | You | The script opens the pull request, and you merge it. Then it comments in the card of the part what its agents used |
| Final check | Script | Checks what is in `develop` after the last merge |
| Review the release | You | The script opens a pull request to `main` with what it checked, and you merge it |
| Finish | Script | Moves the card to Done, comments what the whole feature used and shows the summary |

## The branches

The projects follow Git Flow. This is always on.

| Branch | From | Goes to | What it has |
| :- | :- | :- | :- |
| `main` | | | What was released |
| `develop` | `main` | | The work that is ready for the next release |
| `feature/<card>-base` | `develop` | `develop` | The base of the project |
| `feature/<card>-part-<number>` | `develop` | `develop` | One part, with the card of its subtask |
| `release/<run>` | `develop` | `main` | The release, with the exact commit of the final check |

The script only creates `develop` when it does not exist. After that it never writes to `develop` or `main`: only you merge.

Merge the release with "Create a merge commit". The question and the pull request remind you. A squash or a rebase makes other commits in `main` with the same changes, and then the next release can have conflicts. In the other pull requests, a squash is fine.

A run that created its repository before this change ends as it began, without `develop` and without a release.

## When it does not go as planned

- **A check fails:** the agent that did the work gets the error and corrects it, twice by default. The second time uses a more capable model. Then the flow stops and calls you.
- **An agent is stuck:** it says why, and you answer with a note or end the run.
- **The work goes beyond the spec:** you include it, ignore it or leave it for later, in a new card.
- **You want changes in a pull request:** up to three rounds in each one, by default.
- **The card changed in the board after you approved it:** the script asks before the next part. The agents only follow what you approved.
- **Something interrupts it:** the run is saved, and continues from the step it was in.

## Limits

| What | Limit |
| :- | :- |
| Parts in a feature | 10 |
| Each call of an agent | 30 minutes |
| Spending in a run | About US$ 20, by estimate. Then it asks if it can spend more |
| Corrections, and rounds of changes | 2 and 3 |
| Model of each part | By its level, in [the table of agents](../../config/README.md) |

Except for the time of a call, you can change all of them in [the settings](../../config/README.md).

## The level of a part

The level decides which model writes the tests and the code of a part. The script calculates it, and shows why in the list of parts and in the card.

| Level | When |
| :- | :- |
| `simple` | One module and up to three criteria |
| `medium` | More modules or more criteria |
| `complex` | A hard algorithm |

Any risk raises it by one level: concurrency, security, or a change that can damage data that the user had before the feature. In a project that already exists, also when no old test passes, or when the part changes an old test or a setting. New files of tests and documents do not count as modules.

## What it used

Each card gets one comment with the tokens, an estimate in dollars and the models:

- **The card of a part**, after its merge: its tests, its code, the corrections and the rounds of changes.
- **The card of the feature**, at the end: the total, one line for each part, and one for the shared work, such as the design, the base and the split.

It is a comment, and not in the text of the card, because the script compares that text with what you approved. If the comment cannot be written, the step stops with an error, and the next `nagare run` tries only that step again. Nothing that was merged is lost.

## Weak points

- The dollars in the cards are an estimate of Claude Code. With a subscription, they are not what you pay. A call that passed the time limit records no usage, so the real use can be higher.
- A run that you end before the finish leaves no total in the card of the feature.
- Each line is rounded to cents, and the total is their sum. It can differ by a few cents from the one in the summary.
- If Nagare is updated in the middle of a run, the parts that were already merged get no comment. The total at the end still counts them.
- The agent still answers what the modules, the hard algorithms and the risks are. A wrong answer gives a wrong level.
- The numbers of the levels, such as three criteria, are guesses. They were not measured yet.
- More parts can go to the most capable model, which costs more.

- There are more branches and one more merge for you to approve in each feature. In a small project, this can weigh more than it helps.
- The script alone does not stop a push to `main` or `develop` made outside it. For that, GitHub has to protect the branches.
- If the release is squashed, nothing goes wrong in that run. The next release can have conflicts, where later work changed the same lines. The script only asks for a merge commit, and does not check how you merged. If it happened, merge `main` into `develop` once, with a merge commit.
- A repository can have merge commits turned off on GitHub. Then you have to turn them on before the release.
- If you change the release branch, or solve a conflict in it, nothing checks it again, and `develop` does not get the change.
- If you end the run at the release, the work stays in `develop`, and the card does not go to Done.
- It only creates new repositories, and only in Python. It cannot add a second feature to a project that exists.
- The parts are built one at a time, and each one waits for your merge.
- Both agents of a part can read the spec in the same wrong way, and then the tests accept the mistake.
- The check has no network, so code that needs it is only tested with a fake one.

The complete list is in [CLAUDE.md](../../CLAUDE.md).

## The files

- `workflow.py`: the steps and their order.
- `levels.py`: the level of a part, and why.
- `spec.py`: the format of the spec and of the card.
- `usage.py`: the comments with what the agents used.
- `python_project.py`: the project it creates, and its check.
- [`skills/`](../../skills): the instructions of each agent, in the folders `nagare-design`, `nagare-base`, `nagare-split`, `nagare-acceptance` and `nagare-implement`.

When you change a step in `workflow.py`, update the drawing and the tables here. To run it, see [the commands](../../README.md#the-commands).
