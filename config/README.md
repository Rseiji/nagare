# The settings

[`settings.json`](settings.json) has every setting of Nagare, with its default. The installation creates `~/.config/nagare/settings.json` from it. That is the only file you change, and `nagare settings` shows every value in use and which ones are yours.

An update adds what is new and keeps what you changed. A value that you never changed follows the new default, except in `access`. A change is used from the next step, also in a run that already started. Only the ones in `git` wait for the next run.

| Field | What it is |
| :- | :- |
| `schemaVersion` | The version of this format. It is `1` |
| `board.service` | The service that has your cards. Only `linear` exists today |
| `board.states` | The names that your board gives to work in progress, waiting for you and finished |
| `access.<service>` | What is allowed in a service. Change it with `nagare configure`, which also writes the hooks |
| `agents.<name>.model` | The model, as Claude Code knows it, such as `opus` |
| `agents.<name>.stronger` | The agent that takes over in the second correction. `null` means that there is none, and the same one tries again |
| `agents.reviewer` and `agents.reviewer-alternative` | The two that verify documents. See [who verifies](#who-verifies-a-document) |
| `tasks.<task>` | The agent that does the task. In `tests` and `build` it can be one agent for each level |
| `git.featureBranch` | With `true`, each feature has [a branch of its own](../workflows/new_feature/README.md#the-branch-of-the-feature), which gathers the pull requests of its parts. With `false`, each part goes to the main branch. A run keeps the value it started with |
| `git.mergeParts` | With `true`, the script merges the pull requests of the parts into the branch of the feature, and you review everything in the last one. With `false`, you merge each one. It does nothing without `git.featureBranch` |
| `limits.budgetUsd` | The estimated spending of a run, in dollars. Then it asks if it can spend the same again |
| `limits.corrections` | How often an agent corrects a check that failed, before you are called. A document that a reviewer sends back has the same limit, in a count of its own |
| `limits.reviewRounds` | How often you can ask for changes in the same pull request |
| `limits.reproduceTries` | How often you can give more details of a bug that did not appear |
| `limits.parts` | The most parts that a feature can have |

[`claude-code.settings.example.json`](claude-code.settings.example.json) shows the hooks that `access` becomes in Claude Code.

# Which agent does each task

The script only looks up the table. No agent chooses a model. You can create an agent and use it in `tasks`. `nagare agents` shows the table in use, and `nagare agents --results` shows how each agent did in the runs that ended. Before you change the table, you can [try another one in the benchmark](../benchmarks/README.md#compare-agents).

## The tasks

| Task | When it happens |
| :- | :- |
| `design` | Proposes two designs for a feature |
| `base` | Prepares a new project, before the feature |
| `split` | Divides a feature into parts |
| `tests` | Writes the acceptance tests of a part. Has levels |
| `build` | Builds a part. Has levels |
| `reproduce` | Writes a test that shows a bug |
| `fix` | Finds the cause of a bug and fixes it |

The levels are `simple`, `medium` and `complex`. The script gives one to each part when the feature is split. See [how](../workflows/new_feature/README.md#the-level-of-a-part).

## Who verifies a document

`nagare verify` and the workflows do not use the tasks for this. They take `reviewer`, or `reviewer-alternative` if the first one has the same model as who wrote the document. With both equal to the author, the command refuses to start. A workflow refuses it before it spends anything, for every agent of `design`, `split` and `build`, and the stronger ones too. You can change their models, but `stronger` is always `null`.

The script compares the family, so `opus` and `claude-opus-5-6` are the same. A name that it does not know is compared as it is written.

## When something is wrong

The script checks the file before it creates a run and before each step. With a mistake, such as an unknown field, task or agent, it stops and says where, and nothing is spent. A model that does not exist is only found out in the first call that uses it.

## What cannot be changed here

The isolation, the tools, the network, and your approvals of the spec, the design and the merges. They belong to the engine.

## Weak points

- The level of a part depends on what an agent answers about it, and on limits that were not measured yet.
- The script does not know if the `stronger` agent is really more capable. It trusts the file.
- A name such as `opus` points to the newest model. Results of different months may not be comparable.
- The model written in the card of a part is the one of that moment. It does not change if you change the file later.
- The more capable agent only takes over in the second correction. With `corrections` at 1 or 0, it is never used.
- A limit has no maximum. A high number can spend a lot before you are asked.
- If a new version removes an agent that one of your tasks uses, the update stops until you correct it.
- The benchmark uses the defaults of the repository or the file you give it, and ignores yours.
- In the results, a correction counts against the agent that did the work, even if the mistake was in the tests that another one wrote.
- Nobody checks the model given in `--author-model`. The chat says it about itself.
- Two different models of the same company can still have the same blind spot.
- The results are only numbers for you to read. Nothing changes the table by itself, and with few runs they teach little.
