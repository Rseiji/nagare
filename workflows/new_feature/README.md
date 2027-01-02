# The new-feature workflow

It builds one feature in a new repository, from a card of the board to the last merge. A script follows the steps in a fixed order. Agents only do the work inside a step, and you make the decisions.

## The flow

🙋 is where it stops and waits for you. 🔍 is where [another agent looks for mistakes](#the-verification-of-the-documents), and it can also stop there to ask you. 🔀 is where the script merges, or you with `git.mergeParts` off. ◆ is only with [the branch of the feature](#the-branch-of-the-feature), which is on by default.

```
 Card
      ↓
 Spec ── 🔍 the chat corrects it
      ↓ ───────────────── 🙋 you approve it
 Two designs ── 🔍 their author corrects them
      ↓ ───────────────── 🙋 you choose one
      ↓
 Private repository, with the branch of the feature ◆
 + base of the project
      ↓
 Pull request of the base 🔀
      ↓
 Split into parts ── 🔍 its author corrects it
      ↓
 Each part becomes a subtask in the board
      ↓
 ┌─ For each part, one at a time ──────────────┐
 │  an agent writes the tests                  │
 │      ↓                                      │
 │  another builds it, without seeing them     │
 │      ↓                                      │
 │  the script checks it (up to 2 corrections) │
 │      ↓                                      │
 │  pull request 🔀                            │
 │      ↓                                      │
 │  comment in its card, with what it used     │
 └─────────────────────────────────────────────┘
      ↓
 Final check of every criterion
      ↓
 One pull request with the whole feature ◆ ── 🙋 you merge it in main
      ↓
 The same check, in main ◆
      ↓
 Card in Done, with a comment of what everything used
```

## Who does what

| Step | Who | What happens |
| :- | :- | :- |
| Read the card | Script | Keeps the title and the original request |
| Verify the spec | Agent | Looks for mistakes in it, before you read it. The chat corrects them |
| Approve the spec | You | Nothing is written anywhere before this |
| Save the spec | Script | Writes the approved spec in the card |
| Design | Agent | Proposes two designs and recommends one. It cannot edit files |
| Verify the design | Another agent | Looks for mistakes in both designs. Who wrote them corrects them |
| Choose the design | You | Pick one, or ask for other options |
| Save the design | Script | Writes your choice in the card |
| Create the repository | Script | Creates it, private, with the branch of the feature, and installs only the libraries of the design |
| Build the base | Agent | Sets up the minimal project, without the feature |
| Check the base | Script | Runs style, types and tests |
| Merge the base | Script | Opens the pull request and merges it in the branch of the feature |
| Split the feature | Agent | Gives every criterion to exactly one part, and says what each part touches. The script gives the level |
| Verify the split | Another agent | Looks for mistakes in the parts. Who split the feature corrects them |
| Save the parts | Script | Creates a subtask in the board for each part |
| Tests of a part | Agent | Writes at least one test for each criterion of the part |
| Build a part | Another agent | Builds it, without seeing those tests |
| Check a part | Script | Runs style, types, all the tests and the criteria |
| Merge a part | Script | Opens the pull request and merges it in the branch of the feature. Then it comments in the card of the part what its agents used |
| Final check | Script | Checks all the parts together, after the last one is merged |
| Review the feature | You | The script opens one pull request with everything. You review it, ask for changes or merge it in `main` |
| Check the main branch | Script | Does the final check again, in `main` |
| Finish | Script | Moves the card to Done, comments what the whole feature used and shows the summary |

## The verification of the documents

An agent that did not write the document looks for mistakes in it, in a new call and with another model than the author. It only reads. The script checks the format first, which is free, and then decides what to do with each problem:

| Problem | What happens |
| :- | :- |
| `grave` | The document goes back to its author, with the last version and the list. The author corrects each problem or says why it is not one, and another call reads everything again |
| Your decision | The flow stops and asks you all of them at once, before any correction. It does not use up a correction. What you answer goes to the card and to every later agent |
| Warning | The flow goes on, and you see it |

- **Who corrects:** an agent corrects the designs and the parts. The chat corrects the spec, and sends it with `nagare revise`.
- **The limit:** two corrections, apart from the ones of the format. The second one uses a more capable model. If something grave is left, you choose: one more correction, continue with the problem, or end the run. What you accept is written in the card. Before the limit, you cannot skip a problem.
- **Decisions:** each document stops for them at most twice. After that, they join the last question.
- **A change during the work:** if you accept something beyond the spec, it is verified too, before it goes to the card and to new tests. If it has a problem, you write it again, accept it anyway or give it up.
- **The lock:** the script keeps the fingerprint of each text that passed. It creates the repository, the cards and the parts only from that text.

There is no setting to turn it off. A run that started before this existed ends without it.

## The branch of the feature

| `git.featureBranch` | Where the pull requests go |
| :- | :- |
| `true`, the default | The base and the parts go to `feature/<run>`, such as `feature/rse-30-1`. One last pull request takes the whole feature to the main branch |
| `false` | Each one goes to the main branch |

With it, nothing of an unfinished feature is in the main branch, and one merge brings all of it. You can use a squash in the last one.

| `git.mergeParts` | Who merges the base and the parts |
| :- | :- |
| `true`, the default | The script, after its own check passes. You review the whole feature in the last pull request, and can ask for changes there |
| `false` | You, one by one. The steps are then called "Review", and not "Merge" |

The script only merges into the branch of the feature, and only the commit that it checked. **Only you merge in the main branch.** If GitHub refuses a merge, the script shows why and waits for you.

When you ask for changes in the last pull request, the agent that built the last part makes them. They go through the same check and a new pull request to the branch of the feature. You can also send a change to that branch yourself. The script checks the main branch after the last merge, so your change is checked too.

Both choices are in [the settings](../../config/README.md). A run keeps the ones it started with. Without the branch of the feature, you merge everything.

## When it does not go as planned

- **A check fails:** the agent that did the work gets the error and corrects it, twice by default. The second time uses a more capable model. Then the flow stops and calls you.
- **An agent is stuck:** it says why, and you answer with a note or end the run.
- **The work goes beyond the spec:** you include it, ignore it or leave it for later, in a new card. What you include is verified first.
- **The reviewer cannot finish:** the step ends with an error, and nothing is approved. Run it again.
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

- The verification costs time and money in every feature, and can ask you more questions.
- The reviewer can be wrong. It can miss a mistake, or block a good document. In [our measure](../../benchmarks/documents/README.md), it did this to 2 of 20 good ones.
- In a correction, the reviewer also reads why the author disagreed. A wrong reason that sounds right can convince it.
- Nobody checks that the chat wrote your answers in the spec as you said them. You see the spec again when you approve it.
- With `git.mergeParts`, you only see the code at the end. A mistake in an early part is found after the others were built on it, and the last pull request is bigger to review.
- The changes you ask for at the end go to the agent of the last part, which knows less about the others.
- The script does not wait for the CI of the project before it merges a part.
- A title of up to 60 characters can still be a bad title. The script only counts.
- The script compares the modules of the design and of the parts by their paths, and ignores the text around them. In a name with a path, another one without a dot or a slash, such as `Dockerfile`, is not seen.
- If the main branch changes during a long feature, the last pull request can have conflicts, and you solve them on GitHub. The script does not bring the changes of the main branch to the branch of the feature.
- The problems with the other work of the main branch only appear after the last merge, when the script checks it. The CI of the project, if it has one, can find them before.
- The dollars in the cards are an estimate of Claude Code. With a subscription, they are not what you pay. A call that passed the time limit records no usage, so the real use can be higher.
- A run that you end before the finish leaves no total in the card of the feature.
- Each line is rounded to cents, and the total is their sum. It can differ by a few cents from the one in the summary.
- If Nagare is updated in the middle of a run, the parts that were already merged get no comment. The total at the end still counts them.
- The agent still answers what the modules, the hard algorithms and the risks are. A wrong answer gives a wrong level.
- The numbers of the levels, such as three criteria, are guesses. They were not measured yet.
- More parts can go to the most capable model, which costs more.

- It only creates new repositories, and only in Python. It cannot add a second feature to a project that exists.
- The parts are built one at a time.
- Both agents of a part can read the spec in the same wrong way, and then the tests accept the mistake.
- The check has no network, so code that needs it is only tested with a fake one.

The complete list is in [CLAUDE.md](../../CLAUDE.md).

## The files

- `workflow.py`: the steps and their order.
- `levels.py`: the level of a part, and why.
- `spec.py`: the format of the spec and of the card.
- [`review.py`](../engine/review.py), in the engine: the loop between the author and the reviewer, and the lock.
- `usage.py`: the comments with what the agents used.
- `python_project.py`: the project it creates, and its check.
- [`skills/`](../../skills): the instructions of each agent, in the folders `nagare-design`, `nagare-verify`, `nagare-base`, `nagare-split`, `nagare-acceptance` and `nagare-implement`.

When you change a step in `workflow.py`, update the drawing and the tables here. To run it, see [the commands](../../README.md#the-commands).
