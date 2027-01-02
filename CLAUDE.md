# Nagare

Nagare is a personal software factory: a script drives the flow, and coding agents do the work inside each step. This repository is only the source. `nagare install` copies it to the configuration folder of the user's agent tool, such as `~/.claude`, and what is installed never depends on this repository. It is not a plugin.

The project is in early development. The `new-feature`, `add-feature` and `bugfix` workflows are complete, from the card to Done, but they have not run to the end on a real project yet. The GitHub and Linear actions were tried on the real services, but only one by one. Run these checks before you call a change done; GitHub runs the same ones:

```bash
uv run ruff format --check .
uv run ruff check .
uv run pytest
```

Some tests open the real Claude Code and use the subscription, so they are skipped by default. Run them when you change `claude.py` and after every update of Claude Code:

```bash
NAGARE_REAL_AGENT=1 uv run pytest tests/test_claude_real.py
```

When you change a skill, a prompt or the workflow, suggest a benchmark to the user, with `python3 scripts/nagare.py benchmark`. It uses the subscription, so do not run it without asking.

The tests with the real Claude Code need Linux or WSL, with `bubblewrap` and `socat` installed. The tests in `tests/test_python_project.py` and `tests/test_existing_python.py` need `bubblewrap` too. GitHub skips them, so run them here when you change `sandbox.py`, `python_project.py` or `existing_python.py`.

The engine uses only the Python 3.12 standard library. Ruff and pytest are for development.

Implementation order: the workflow for a new feature in a new repository was built first. The hooks (`configure` and the adapters) come next.

## Folder structure

```
nagare/
├── CLAUDE.md                 instructions for agents (this file)
├── README.md                 introduction for people
├── .github/workflows/        lint and tests on GitHub
├── adapters/
│   ├── claude_code.py        copies Nagare to the folder of Claude Code
│   └── setup.py              install and update
├── agents/
│   ├── README.md             the format, and how the user changes it
│   └── agents.json           which agent does each kind of task, by default
├── benchmarks/
│   ├── README.md             what it measures, and how to add a project
│   ├── runner.py             builds the projects, with an autopilot, and writes the report
│   ├── exam.py               applies an exam that no agent saw
│   ├── program.py            what every exam uses to run the program
│   ├── fakes.py              fake GitHub and Linear, also for the tests
│   └── <project>/            its spec, its exam and a right solution
├── config/                   example of the hooks generated for each agent tool
├── docs/
│   └── research/             software factory research
├── hooks/
│   ├── template.json         starting point for a new integration
│   └── integrations/         one manifest per service, such as linear.json
├── scripts/
│   └── nagare.py             the only command: install, update, login, start, next, run, answer, status, agents and benchmark
├── skills/                   how the chat and the agents do each step. A tool that only one skill uses is in its folder
├── tests/                    tests of the engine, the workflow and the command
└── workflows/
    ├── engine/               steps, limits, saved state, agent, sandbox, git, GitHub, MCP and Linear
    ├── example.py            small flow with a fake agent
    ├── add_feature/          a feature in a Python project that already exists
    │   ├── README.md         how it works, with a drawing of the flow
    │   ├── workflow.py       what changes from new_feature
    │   └── existing_python.py installs the project, and finds how to check it
    ├── bugfix/               a bug in a Python project that already exists
    │   ├── README.md         how it works, with a drawing of the flow
    │   └── workflow.py       its steps. The study of the project comes from add_feature
    └── new_feature/          one folder for each workflow
        ├── README.md         how it works, with a drawing of the flow
        ├── workflow.py       the steps of a new feature in a new repository
        ├── python_project.py the Python project it creates, and its check
        └── spec.py           format of the spec and of the card
```

Planned, not created yet. Create a folder only when its first real file exists:

| Folder | Purpose |
| :- | :- |
| `instructions/` | Universal rules, copied to the user's machine |

When you add, move or remove a folder, update this section in the same change.

## Working rules

- Do not turn a design into code unless the user asks for the implementation. Answering a design question is not that request.
- Check what is decided before you build. Design lives in the planning documents linked in `README.md`. If something is marked as a proposal or is missing, ask.
- Write down the weak points of each idea in the document that describes it.
- Write documentation in English. The planning documents in Google Drive are in Portuguese.
- Use conventional commit prefixes, as in the history: `feat:`, `docs:`.
- Put the code of the Linear card being solved in the branch name, so the two can be linked: `<type>/<card>-<short-description>`, such as `feat/rse-7-configure`. If there is no card for the work, ask the user before creating the branch.
- Do not commit or push unless the user asks. Only the user merges.
- Always run the same checks as the CI on this machine before you push or open a pull request, and push only when they pass. This saves CI runs.
- Never commit credentials or a user's own permission choices.

## Integration manifests

Each file in `hooks/integrations/` describes one service and follows `hooks/template.json`.

- `actions` groups the service's action names into `read`, `write` and `delete`. Use the exact names the service exposes, and put each action in one group only.
- `defaults.enabled` turns the integration on or off. When it is off, every action of the service is blocked.
- `defaults.read`, `write` and `delete` accept `allow`, `ask` or `deny`.
- Manifests hold defaults only. The user's choices go to the hooks on their machine, never back to this repository.
- When you change `linear.json`, update `config/claude-code.settings.example.json` to match.

## Design decisions to respect

- Code controls the order, the limits and the checks. Agents never decide which step comes next.
- Final rules are written directly in each tool's hooks file. There is no separate permissions file and no runtime command that evaluates them.
- Agents opened by the script read, edit, test and lint only inside an isolated copy of the project. Commits, GitHub, pull requests and Linear belong to the script.
- A failed check gets at most two corrections, and the second uses a more capable model. After that, the flow stops and calls the user.
- Code written by an agent only runs in the sandbox, also when the script checks it. The script installs the libraries, and only the ones in the approved design.
- The script decides by what it checks itself. The agent's summary is only shown to the user.
- The engine gives an agent the least it needs: a copy of the project, the file tools, one check command, no network and no connections. Nothing in `.git` or `.claude` may change, because it could run outside the sandbox later.
- The script never merges, deletes, forces a push, writes to `main` or `develop`, or makes a repository public. Do not add an action like these without asking the user.
- The script uses Linear through its official MCP server. The access the user gave in the browser stays in `~/.config/nagare/linear.json`, readable only by the user. Never print it, log it or pass it to an agent.
- An interrupted step runs again from the start. A step that creates something outside the run folder must first check whether it already exists.
- Only `nagare answer` records a decision of the user. An agent must never run it without the user's approval. The rule that the installation adds to the user's settings asks for a click each time; do not remove it or add a rule that allows the command.
- There is no `.claude` folder in this repository. What the user's `.claude` needs from Nagare comes from the installation, and works in any folder.
- The installation adds to what the user has and never replaces it. It only changes its own files, and keeps a backup of what the user changed in them.
- The autopilot that answers in the place of the user lives only in `benchmarks/`, with the fake GitHub and Linear. Never connect it to the real ones.
- The agents never see an exam of the benchmark. Do not mention one in a skill or in a prompt.
- Each workflow has its own folder in `workflows/`, with a README that draws its flow. Update the README when you change its steps.
- In `add_feature`, an old test or a setting only changes after the user sees the difference and accepts it. The approval is for that exact change.
- `add_feature` inherits from `NewFeature`. Change a shared step there, and keep here only what is different.
- In `bugfix`, no fix starts before the script sees a test fail because of the bug and the user confirms it.
- The script chooses the agent of each task, in the table of `agents/agents.json`. An agent never chooses a model. A new call says its kind of task, and a new kind goes in `TASKS`, in the table and in its README.
- The choices of the user are in `~/.config/nagare/agents.json`. The table can only change who does a task, and never the isolation, the limits or the approvals.
- There is one entry point, the `nagare` command in `scripts/nagare.py`. A new action is a subcommand, not another script. The exception is a tool that serves only one skill, such as `draw.py` in `skills/nagare-diagram/`: it stays in the folder of the skill, and uses only the Python standard library.
- In a skill, write `{{nagare}}` where the command goes. The installation replaces it with the real path.
- A diagram only appears when the user asks. The chat says what is in it, and the code decides the places.
- There is one adapter per agent tool, in Python, in `adapters/`.

## Known weak points

- The click on `nagare answer` depends on a rule that matches the text of the command. It may also ask for a click in other commands that have both words. An agent that wrote the command in another way, or edited the saved run, would get around it.
- A change in this repository only reaches the user's machine with `nagare update`. Nothing warns that the installed version is old.
- An update runs what is in `main` on GitHub. Whoever can write there can run code on the user's machine.
- There is no command to go back to an older version. Use `nagare update --from` with a copy of the repository at that commit.
- There is no command to remove Nagare yet. Backups are never deleted either.
- An update waits for a step to end, but it can happen between two steps. Then the rest of that run uses the new program and skills.
- The installation rewrites the whole settings file to add its rule. A change that another program makes in the same instant can be lost.
- On Windows the program still runs in WSL, so the skills installed there stop working if the distribution is renamed or removed.
- The fake agent proves the engine, not the quality of the skills. The benchmark tries them, but only on small and clean projects, and its results vary.
- A diagram shows what the chat understood. It can be different from the code, and it does not change when the code does.
- After the user edits the Excalidraw file, the image stays as it was. They have to export a new one there.
- The image is an SVG, because Python alone cannot draw text in a PNG. Some programs do not show it.
- The diagrams run with the Python of the machine where the chat is. On Windows, it may not be installed.
- The size of the text in a diagram is an estimate, so a box can be wider than its text.
- `nagare-rules-check` depends on `/doctor prompt-audit`, which belongs to Claude Code and can change in an update. Only the user can start it.
- The weak points of `add-feature` and `bugfix` are in the README of each one. The benchmark does not cover them yet.
- The weak points of the table of agents are in `agents/README.md`.
- The weak points of the benchmark are in `benchmarks/README.md`.
- The script checks that the acceptance criteria are a numbered list, not that they can be tested. That depends on the spec skill and on the user.
- The sections of a spec are recognized by their order. Swapped sections pass the check.
- The script replaces the text of the card. It keeps what was there when the run started, but an edit made during the run is lost.
- Two designs can still be almost the same. Only the user can tell.
- The automatic tests use fake versions of GitHub and Linear. The real services were only tried by hand, on a private repository and on a test card.
- The names and the answers of Linear's MCP actions can change without notice. Then the script stops until it is adapted.
- The access to Linear covers everything the user can do there, also deleting. Its limits exist only in this code.
- If the access to Linear cannot be renewed, the flow stops until the user logs in again.
- Cards and comments created in Linear end with a mark, which the script uses to avoid duplicates. If the user removes the mark, or deletes the comment, repeating that step creates it again.
- The script uses the user's whole `gh` login, so its limits exist only in this code.
- A repository is recognized as ours by its description. If the user edits it before the run saves the step, the script stops as if the name were taken.
- Linear may rewrite the Markdown it receives, so comparing a card with the saved spec can show a difference that nobody made.
- The check command runs without network and cannot read the home folder, so the projects use `/usr/bin/python3`. A feature that needs the network can only be tested with a fake one.
- The libraries come from names an agent wrote and the user approved. A wrong name that exists on PyPI is installed. Packages that run their own code to install are refused.
- The check undoes changes in its own files, and ignores the usual ways around it. An agent could still write a weak test, or silence a rule in the code.
- The created projects have no check on GitHub, only the one on this machine.
- An agent step that was interrupted continues from the files it left, and not from a clean copy.
- Who builds a part does not see its acceptance tests, but the two agents can still read the spec in the same wrong way.
- The script checks that each criterion has a test with its number, not that the test is good. A test that always passes is accepted.
- An agent may not say that it went beyond the spec. The user only sees it in the pull request.
- If a vague design makes the acceptance tests wrong, the corrections are spent on code that was right.
- A change the user asks for in a pull request can go against an acceptance test. Then the check fails until the user is called.
- The comparison of the card with the approved spec ignores punctuation, so a small edit in it may pass.
- What the user merged is only checked as a whole at the end. If that fails, the user fixes it on GitHub, because no agent works after the last merge.
- The run ends when the card goes to Done. Cards left for later stay open under it.
- The script does not know if a part is too big or has the wrong level. The user only sees it in the list or in the pull request.
- With the home folder closed, a write outside the copy may seem to work, but the file is thrown away. This can confuse an agent.
- What a used-up subscription looks like was inferred from the format of its events. It has not been seen in a real run.
- A call that passes the time limit records no usage, so the spending total is lower than the real one.
- An agent call that was interrupted is repeated, and what the lost call used may not be recorded.
- The state folder keeps the spec, errors and answers as plain text. Only the user's account can read it, but it may hold private data.

- Hooks are not a full barrier: a terminal command such as `gh` or `curl` bypasses an integration's hook. Credentials need minimal access too.
- The hook filter depends on the connection name. The example assumes `linear`; with another name, no rule matches.
- The example hooks have not been tested in Claude Code, including the final rule for actions outside the list.
