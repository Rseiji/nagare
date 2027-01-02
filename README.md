# Nagare

Nagare is a personal software factory: a local setup where coding agents take a feature from an approved spec to reviewed pull requests, within limits you define.

**Status:** early development. The workflows for a feature, in a new repository or in a Python project that already exists, and for a bug are complete from a Linear card to the last merge, but they have not been proved on a real project yet.

## Why "Nagare"

*Nagare* (流れ) is Japanese for "flow". It is also used for work on a production line, as in *nagare sagyō* (流れ作業). The name came from looking for a Japanese word related to factories.

It also describes the intent: work moves through a fixed sequence of steps. A script keeps the order, agents do the work inside each step, and you approve the spec, choose the design and merge every pull request.

## Documentation

| Where | What you find |
| :- | :- |
| [Research](docs/research/software-factory.md) | Software factory cases and the reasoning behind the project |
| [Planning](https://docs.google.com/document/d/1TSCArXmkiowRwe1NkC5aQOcEDMGszzbHSOSezWKhhAQ/edit) | Features, permissions and adapters (Portuguese, restricted access) |
| [Workflows](https://docs.google.com/document/d/1hq3z7vGOykdLMSD6g16XMHIgEba_fb1EO_B1VYZkwMQ/edit) | Each step of the flow and its weak points (Portuguese, restricted access) |

## Entry points

This repository is only the source. Install it on your machine, and it works in any folder:

```bash
python3 scripts/nagare.py install
```

After that, everything is done with one command, `nagare`. The installation copies the skills to `~/.claude/skills`, the program to `~/.claude/nagare` and the command to `~/.local/bin`, and adds to `~/.claude/settings.json` the rules that ask for your click before an answer is recorded, before an action that you want to approve, and before Claude edits that file. It also copies Nagare's rules for Claude to `~/.claude/rules`. What you already have there stays, and your own changes to Nagare's files go to a backup in `~/.claude/nagare/backups`. Nothing installed depends on this repository, so you can move it or delete it.

To bring what was merged into `main` to your machine, run `nagare update`, or ask for it in the chat. It downloads the newest version from GitHub. To try something before the merge, use your own copy of the repository:

```bash
nagare update --from ~/nagare
```

If you use WSL and open Claude Code on Windows, such as in the desktop app, add `--windows` to the installation. Updates remember it. The skills also go to the `.claude` of your Windows user, and the program keeps running in WSL.

It needs Python 3.12 on Linux or WSL. The workflows also need Claude Code, `uv`, `bubblewrap`, `socat` and a logged-in `gh`. Run `nagare configure` once to choose what is allowed in Linear and GitHub, and `nagare login` to connect to it, in the browser.

### The commands

You can type them in any terminal. In practice, the chat runs most of them for you. `nagare --help` lists all of them, and `nagare start --help` explains one.

**Keep it on your machine**

| Command | What it does | When to use it |
| :- | :- | :- |
| `nagare update` | Downloads what was merged into `main`, shows the new commits and installs them | After each merge. `--from <folder>` uses a local copy instead |
| `nagare configure` | Asks what is allowed in each service: reading, writing and deleting. It can also leave the chat only with the `nagare` command. Shows the choice of now, and keeps a backup | Once, and when you want to change it. Only you can answer, in a terminal |
| `nagare login` | Opens the browser to connect Nagare to the board, which is Linear today | Once, and again if the access is lost |
| `python3 scripts/nagare.py install` | Installs this copy of the repository | Only the first time |

**Follow a feature**

| Command | What it does | When to use it |
| :- | :- | :- |
| `nagare start` | Creates a run from a card and a file with the spec | To begin. Nothing is built yet |
| `nagare run` | Runs the steps until it ends or needs you | To move forward |
| `nagare next` | Runs one step and stops | To follow closely. This is what the chat does |
| `nagare answer` | Records your decision, such as approving the spec or choosing the design | When the run stops with a question. Claude Code asks for your click |
| `nagare revise` | Sends the spec again, with an answer to each problem of the reviewer | The chat uses it when the spec has problems |
| `nagare status` | Shows the progress, the question and the spending of a run, or lists all of them | To find out where you are |

A whole feature looks like this:

```bash
nagare start RSE-30 --spec spec.md --workflow new-feature --repository my-tool
nagare run                                # stops to ask if you approve the spec
nagare answer rse-30-1 approve
nagare run                                # stops with two designs
nagare answer rse-30-1 1
nagare run                                # stops with a pull request
nagare answer rse-30-1 merged             # after you merged it on GitHub
```

For a project that is already on GitHub, use `--workflow add-feature`, or `--workflow bugfix` with a bug report, and its name in `--repository`.

`rse-30-1` is the first run of the card RSE-30. When there is a question, `nagare status rse-30-1` shows the answers you can give. To ask for something different, add a note, such as `nagare answer rse-30-1 redo --note "No database"` for other designs, or `changes --note "..."` for a pull request.

When a step starts and ends, and in `nagare status <run>`, you see who acts, how far the run is and what is happening:

```text
🔧 Check part 1: the script runs style, types, tests and the criteria
   █████████░░░░░░░░░░░  step 17 of 33
✅ Check part 1: The tests passed.

🔧 rse-30-1: ready
   ██████████░░░░░░░░░░  step 18 of 33
   Open the pull request of part 1: the script sends the work to GitHub
```

- **Who acts:** 🔧 the script, 🤖 an agent or 👤 you.
- **What happened:** ✅ it ended, ❌ it failed, 🔁 it goes back to an earlier step because you asked, ⚠️ it was interrupted.
- **How the run is:** 🙋 it waits for your answer, ⏸️ it is paused, 🛑 you stopped it, ✅ it is done.

Nobody knows how many steps a feature has before an agent splits it in parts. Until then the bar has one block for each step that ended, and no end: `███░…  step 4 of at least 18`. The bar counts steps, not time. The chat is only told when a step ends, so it does not show live what happens inside one. For a long failure, only the first lines appear.

To see how it works without spending tokens, use the example, with a fake agent:

```bash
echo "Say hello." > /tmp/spec.md
nagare start RSE-1 --spec /tmp/spec.md --workflow example
nagare run
nagare answer rse-1-1 approve
nagare run
```

**Use the board**

| Command | What it does |
| :- | :- |
| `nagare board search "login error"` | Finds cards |
| `nagare board show RSE-16` | Shows a card and its comments |
| `nagare board create "Title" --project Nagare --text-file card.md` | Creates a card |
| `nagare board move RSE-16 "In Review"` | Puts a card in another state |
| `nagare board edit RSE-16 --title "New" --text-file card.md` | Changes the title, the text or both. The new text replaces the old one |
| `nagare board comment RSE-16 --text-file note.md` | Comments on a card |

**Use GitHub**

| Command | What it does |
| :- | :- |
| `nagare code push` | Sends the branch of the folder. It never forces, and never writes to `main` or `develop` |
| `nagare code open-pr "Title" --text-file pr.md` | Opens a pull request for a branch that was sent |
| `nagare code show-pr 17` | Shows a pull request and its checks |

They work in the current folder, or in the one you give with `--folder`.

Before each action in Linear or GitHub, here and in the workflows, Nagare checks the rules you chose in `nagare configure`. They are in the settings of Nagare, and also as hooks in the `settings.json` of Claude Code, which applies them to the chat. If an action is blocked or has no rule, Nagare refuses it. If your choice was to be asked, a workflow stops with a question, and a `board` or `code` command needs `--approved`, which asks for your click in the chat.

`nagare configure` also asks how the chat can use each service. If you choose only `nagare`, Claude's own connection to it is blocked, and so are `gh` and `curl` to it, in all your projects. It starts as no, because `nagare` does not have a command for everything yet. This is not a full barrier: a command written in another way can get through.

**Look for mistakes in a document**

```bash
nagare verify plan.md --type plan --request request.md --author-model opus
```

An agent that did not write the document reads it, with another model than the author, and lists what would make the work go wrong. Each problem is grave, a decision for you, or a warning. It changes nothing and approves nothing.

- **Types:** `spec`, `bug-report`, `design`, `split`, `prd` and `plan`.
- **`--request`:** a file with what was asked. For a `design` or a `split`, it is the approved spec. A `split` also needs `--design`, and both accept `--decisions`, with what you decided.
- **`--project`:** the repository that the document talks about. Only what was committed is seen.

It uses your subscription. We [measured how often it is right](benchmarks/documents/README.md): it found the 20 mistakes that we planted, and blocked 2 of 20 good documents. The workflows [use the same reviewer](workflows/new_feature/README.md#the-verification-of-the-documents) in every spec, design and split. Outside them, a rule tells the chat to use it before it follows a plan. The results are in `~/.local/state/nagare/verifications/`.

**Choose who does each task**

`nagare agents` shows which model does each kind of task, and `nagare agents --results` shows how each one did so far. To change one, use `agents` and `tasks` in your settings. See [what each setting is](config/README.md).

**Change the settings**

Your settings are in one file, `~/.config/nagare/settings.json`. The installation creates it with [every default](config/settings.json):

- **`board`:** which service has your cards, and the names of its states. Linear is the only one that exists today.
- **`access`:** what is allowed in each service. Use `nagare configure` to change it, because it also writes the hooks of Claude Code. If the two are different, Nagare refuses every action.
- **`agents` and `tasks`:** which model does each kind of task.
- **`git`:** if each feature gathers its pull requests in a branch of its own, which you merge at the end, or if each one goes to the main branch.
- **`limits`:** how much a run can spend, and how often something is tried before you are called.

`nagare settings` shows every value in use, and which ones are yours.

An update adds what is new and keeps what you changed. A value that you never changed follows the new default, except in `access`, which only you change. The update says what it did, and keeps a backup.

**Draw something**

In the chat, ask for a drawing, such as "draw how the login works". You get an image and a file that you can edit in [excalidraw.com](https://excalidraw.com). Nothing is sent to Excalidraw.

**See if a text looks like AI**

In the chat, give a text in Portuguese or English and ask if it looks written by AI. You get the passages that look like it, with the reason for each one and how strong the sign is. This is often wrong, both ways, so it is a hint and not a proof. Do not use it to accuse anyone. The signs also change with each new model, so the list gets old.

**Measure Nagare**

`python3 scripts/nagare.py benchmark` builds five small projects with real agents and examines each one with tests that they never saw. It only works in this repository, and it uses your subscription. See [the benchmark](benchmarks/README.md). With `--documents`, it measures the agents that review documents. See [the first result](benchmarks/documents/README.md).

### Where things are

Each run is saved in `~/.local/state/nagare/runs/`, outside any repository. If something interrupts it, `next` or `run` continues from the step it was in.

- [`skills/nagare-feature`](skills/nagare-feature/SKILL.md): how the chat starts and follows the workflow.
- [`skills/nagare-spec`](skills/nagare-spec/SKILL.md): how the chat interviews you, and the format of a spec.
- [`skills/nagare-design`](skills/nagare-design/SKILL.md): how an agent proposes two designs. Adapted from pstack, under the MIT License.
- [`skills/nagare-base`](skills/nagare-base/SKILL.md) and [`skills/nagare-split`](skills/nagare-split/SKILL.md): how agents set up the project and split the feature. The second is adapted from pstack.
- [`skills/nagare-acceptance`](skills/nagare-acceptance/SKILL.md) and [`skills/nagare-implement`](skills/nagare-implement/SKILL.md): how one agent writes the tests of a part, and another builds it. The second is adapted from pstack.
- [`skills/nagare-diagram`](skills/nagare-diagram/SKILL.md): how the chat draws a diagram when you ask, with the program that draws it.
- [`skills/nagare-rules-check`](skills/nagare-rules-check/SKILL.md): what the chat does when you ask if a repository has too many rules. It uses `/doctor prompt-audit`, from Claude Code, which only you can start.
- [`skills/nagare-ai-text`](skills/nagare-ai-text/SKILL.md): how the chat points at what looks written by AI in a text. Adapted from humanizer, under the MIT License.
- [`skills/nagare-existing`](skills/nagare-existing/SKILL.md): what every agent also receives when the project already exists.
- [`skills/nagare-bug-report`](skills/nagare-bug-report/SKILL.md), [`skills/nagare-reproduce`](skills/nagare-reproduce/SKILL.md) and [`skills/nagare-fix`](skills/nagare-fix/SKILL.md): how the chat writes a bug report, and how agents reproduce the bug and fix it.
- [`skills/nagare-verify`](skills/nagare-verify/SKILL.md): how an agent looks for mistakes in a document that another one wrote.
- [`skills/nagare-update`](skills/nagare-update/SKILL.md): how the chat updates Nagare when you ask.

The access rules come from these files:

- [`hooks/integrations/linear.json`](hooks/integrations/linear.json): the actions of Linear. What Nagare suggests for them is in [`config/settings.json`](config/settings.json).
- [`hooks/integrations/github.json`](hooks/integrations/github.json): the same for GitHub. Merging is blocked, like deleting.
- [`hooks/template.json`](hooks/template.json): the starting point for a new integration.
- [`config/claude-code.settings.example.json`](config/claude-code.settings.example.json): the hooks they become in Claude Code. Use `nagare configure` instead of copying it.
- [`rules/nagare-access.md`](rules/nagare-access.md): tells Claude, in any project, not to change your access rules.
- [`rules/nagare-integrations.md`](rules/nagare-integrations.md): tells Claude to use Linear and GitHub through `nagare`.

One more rule is not about access. [`rules/nagare-verify.md`](rules/nagare-verify.md) tells Claude to verify a plan or a PRD before it follows it.

## Using Nagare

There are three workflows, each with its own page and a drawing of the flow:

- [`new-feature`](workflows/new_feature/README.md) builds a feature in a new repository.
- [`add-feature`](workflows/add_feature/README.md) adds a feature to a Python project that already exists. It studies the project first, skips the base, and asks you before an old test changes.
- [`bugfix`](workflows/bugfix/README.md) fixes a bug in a Python project that already exists. It only starts the fix after a test shows the bug and you confirm it.

After the installation, open Claude Code in any folder and ask to build a feature with Nagare. This is what happens in `new-feature`:

1. **Ask:** describe the feature in the chat, starting from a card. The agent interviews you and writes a spec with acceptance criteria in the card.
2. **Approve the spec:** another agent looks for mistakes in it first, and the chat corrects them with you. No code is written before you approve. The script takes over from here and reports each step in the chat.
3. **Choose the design:** an agent proposes two options and recommends one. Another one looks for mistakes in them. You pick.
4. **Create the project:** the script creates a private repository, and an agent sets up the minimal project with lint and tests. It is the first pull request in the branch of the feature.
5. **See the parts:** an agent splits the feature into small parts, and another one looks for mistakes in the split. Each one becomes a subtask in the board with its own model.
6. **Build each part:** one agent writes the acceptance tests and another implements the part without seeing them. The script checks it and opens a pull request. Then it merges the part in the branch of the feature and starts the next one. You can [review and merge each part yourself](config/README.md) instead.
7. **Review the whole feature:** the script checks every acceptance criterion in the branch of the feature and opens one last pull request. You review it, ask for changes or merge it, and it takes everything to `main`. Only you merge there. You can [turn the branch off](config/README.md), and then you merge each part in `main`.
8. **Finish:** the script checks `main`, moves the card to Done and shows the time, the failed checks and the estimated spending.

Each card also gets a comment with the tokens and an estimate in dollars: a part after its merge, and the feature at the end, with the total. The estimate comes from Claude Code. With a subscription, it is not what you pay.

The flow stops and asks you when a reviewer finds something that only you can decide, when a part still fails after two corrections, or when the work goes beyond the approved spec or design.
