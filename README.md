# Nagare

Nagare is a personal software factory: a local setup where coding agents take a feature from an approved spec to reviewed pull requests, within limits you define.

**Status:** early development. The workflow for a new feature is complete, from a Linear card to the last merge, but it has not been proved on a real project yet.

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

After that, everything is done with one command, `nagare`. The installation copies the skills to `~/.claude/skills`, the program to `~/.claude/nagare` and the command to `~/.local/bin`, and adds to `~/.claude/settings.json` the rule that asks for your click before an answer is recorded. What you already have there stays, and your own changes to Nagare's files go to a backup in `~/.claude/nagare/backups`. Nothing installed depends on this repository, so you can move it or delete it.

To bring what was merged into `main` to your machine, run `nagare update`, or ask for it in the chat. It downloads the newest version from GitHub. To try something before the merge, use your own copy of the repository:

```bash
nagare update --from ~/nagare
```

If you use WSL and open Claude Code on Windows, such as in the desktop app, add `--windows` to the installation. Updates remember it. The skills also go to the `.claude` of your Windows user, and the program keeps running in WSL.

It needs Python 3.12 on Linux or WSL. The `new-feature` workflow also needs Claude Code, `uv`, `bubblewrap`, `socat` and a logged-in `gh`. Run `nagare login` once to connect it to Linear, in the browser.

To see the engine without spending tokens, run the example:

```bash
echo "Say hello." > /tmp/spec.md
nagare start RSE-1 --spec /tmp/spec.md --workflow example
nagare run
nagare answer rse-1-1 approve
nagare run
```

| Command | What it does |
| :- | :- |
| `install` | Installs this copy of the repository |
| `update` | Installs the newest version, from GitHub |
| `login` | Connects Nagare to Linear, in the browser |
| `start` | Creates a run from a card code and a spec |
| `next` | Runs one step and stops |
| `run` | Runs steps until the end or until you are needed |
| `answer` | Records your decision |
| `status` | Shows a run, or lists all of them |

Each run is saved in `~/.local/state/nagare/runs/`, outside any repository. If something interrupts it, `next` or `run` continues from the step it was in.

- [`skills/nagare-feature`](skills/nagare-feature/SKILL.md): how the chat starts and follows the workflow.
- [`skills/nagare-spec`](skills/nagare-spec/SKILL.md): how the chat interviews you, and the format of a spec.
- [`skills/nagare-design`](skills/nagare-design/SKILL.md): how an agent proposes two designs. Adapted from pstack, under the MIT License.
- [`skills/nagare-base`](skills/nagare-base/SKILL.md) and [`skills/nagare-split`](skills/nagare-split/SKILL.md): how agents set up the project and split the feature. The second is adapted from pstack.
- [`skills/nagare-acceptance`](skills/nagare-acceptance/SKILL.md) and [`skills/nagare-implement`](skills/nagare-implement/SKILL.md): how one agent writes the tests of a part, and another builds it. The second is adapted from pstack.
- [`skills/nagare-update`](skills/nagare-update/SKILL.md): how the chat updates Nagare when you ask.

The hooks come after the workflow. Their first files are already here:

- [`hooks/integrations/linear.json`](hooks/integrations/linear.json): what an agent may do in Linear.
- [`hooks/template.json`](hooks/template.json): the starting point for a new integration.
- [`config/claude-code.settings.example.json`](config/claude-code.settings.example.json): the hooks those permissions become in Claude Code. It has not been tested, so do not replace your own settings file with it.

## Using Nagare

The first workflow builds a new feature in a new repository. After the installation, open Claude Code in any folder and ask to build a feature with Nagare. This is what happens:

1. **Ask:** describe the feature in the chat, starting from a Linear card. The agent interviews you and writes a spec with acceptance criteria in the card.
2. **Approve the spec:** no code is written before this. The script takes over from here and reports each step in the chat.
3. **Choose the design:** an agent proposes two options and recommends one. You pick.
4. **Review the base:** the script creates a private repository, and an agent sets up the minimal project with lint and tests. It arrives as its own pull request.
5. **See the parts:** an agent splits the feature into small parts. Each one becomes a Linear subtask with its own model.
6. **Review each part:** one agent writes the acceptance tests and another implements the part without seeing them. The script checks it and opens a pull request. You merge it and say so in the chat, and only then does the next part start.
7. **Finish:** after the last merge, the script checks every acceptance criterion again, moves the card to Done and shows the time, the failed checks and the estimated spending.

The flow stops and asks you when a part still fails after two corrections, or when the work goes beyond the approved spec or design.
