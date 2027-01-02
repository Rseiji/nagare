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

Implementation order: the workflows were built first. Of the hooks, the check covers Linear, GitHub and `git`. `nagare configure` can also leave the chat only with the `nagare` command. What is missing is GitHub through its MCP server.

## Folder structure

```
nagare/
├── CLAUDE.md                 instructions for agents (this file)
├── README.md                 introduction for people
├── .github/workflows/        lint and tests on GitHub
├── adapters/
│   ├── claude_code.py        copies Nagare to the folder of Claude Code
│   ├── claude_hooks.py       writes the access rules as hooks of Claude Code, reads them and runs them
│   ├── configure.py          asks the user what is allowed in each service
│   ├── manifests.py          reads and checks the files of hooks/integrations
│   └── setup.py              install and update
├── benchmarks/
│   ├── README.md             what it measures, and how to add a project
│   ├── runner.py             builds the projects, with an autopilot, and writes the report
│   ├── exam.py               applies an exam that no agent saw
│   ├── program.py            what every exam uses to run the program
│   ├── fakes.py              fake GitHub and board, also for the tests
│   ├── reviewers.py          measures the reviewers of documents
│   ├── documents/            the documents for that, with the planted mistakes, and the first run
│   └── <project>/            its spec, its exam and a right solution
├── config/
│   ├── README.md             what each setting is, and the weak points of the table of agents
│   ├── settings.json         every setting, with its default. The installation creates the file of the user from it
│   └── claude-code.settings.example.json  example of the hooks made from it
├── docs/
│   └── research/             software factory research
├── hooks/
│   ├── template.json         starting point for a new integration
│   └── integrations/         one manifest per service, such as linear.json
├── rules/                    rules for Claude in any project. The installation copies them to the rules folder of the user
├── scripts/
│   └── nagare.py             the only command: install, update, configure, login, board, code, start, next, run, answer, revise, verify, status, settings, agents and benchmark
├── skills/                   how the chat and the agents do each step. A tool that only one skill uses is in its folder
├── tests/                    tests of the engine, the workflow and the command
└── workflows/
    ├── engine/               steps, limits, saved state, agent, the settings, the check of the access rules, the messages of the progress, the verification of documents and its loop, sandbox, git, GitHub, MCP, the board and Linear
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
        ├── levels.py         how hard a part is, which decides its agent
        ├── usage.py          the comments in the cards with the tokens and the estimate in dollars
        └── spec.py           format of the spec and of the card
```

Create a folder only when its first real file exists.

When you add, move or remove a folder, update this section in the same change.

## Commands

Everything goes through `nagare`, which is `scripts/nagare.py`. Each command has `--help`. When you add, change or remove one, update this map in the same change.

| Command | What it does |
| :- | :- |
| **Installation** | |
| `nagare install [--windows]` | Installs this copy of the repository. Only works in the repository |
| `nagare update [--from <folder>]` | Installs what is in `main` on GitHub, or in a folder |
| `nagare login` | Connects to the board, in the browser |
| **Settings** | |
| `nagare configure` | Asks what is allowed in each service, and writes the settings and the hooks. Only the user can answer, in a terminal |
| `nagare settings` | Shows every setting, and which ones are of the user |
| `nagare agents [--results]` | Shows which agent and model does each kind of task, or how each one did in the runs that ended |
| **Workflows** | |
| `nagare start <card> --spec <file> --workflow <name> [--repository <name>] [--author-model <model>]` | Creates a run. The workflows are `new-feature`, `add-feature`, `bugfix` and `example` |
| `nagare next [<run>]` | Runs one step and stops |
| `nagare run [<run>]` | Runs steps until the end, or until the user is needed |
| `nagare answer <run> <choice> [--note <text>] [--note-file <file>]` | Records a decision of the user. It takes only one of the two notes, and needs their click |
| `nagare revise <run> --spec <file> --answers <file> [--author-model <model>]` | Sends the spec again after the reviewer found problems. The answers have one line each, such as `1. corrected: what changed` or `2. disagree: the reason`. It approves nothing |
| `nagare verify <file> --type <type> --request <file> [--author-model <model>] [--project <folder>] [--design <file>] [--decisions <file>]` | Asks another agent for mistakes in a document, and saves what it found. Uses the subscription. It ends with 1 if something is grave or needs the user |
| `nagare status [<run>]` | Shows a run and its progress, or lists all of them |
| **Board** | |
| `nagare board search <text>` | Finds cards by words |
| `nagare board show <card>` | Shows a card and its comments |
| `nagare board create <title> --project <name> --text-file <file>` | Creates a card |
| `nagare board edit <card> [--title <title>] [--text-file <file>]` | Changes the title, or replaces the whole text |
| `nagare board move <card> <state>` | Puts a card in another state |
| `nagare board comment <card> --text-file <file>` | Comments on a card |
| **Code** | |
| `nagare code push` | Sends the branch of the folder. Never forces |
| `nagare code open-pr <title> --text-file <file> [--base <branch>]` | Opens a pull request for a branch that was sent |
| `nagare code show-pr <number>` | Shows a pull request and its checks |
| **Development** | |
| `python3 scripts/nagare.py benchmark [<project>...] [--times <n>] [--jobs <n>] [--agents <file>]` | Tries Nagare on small projects with real agents, and with another table of agents if given. Uses the subscription, and only works in the repository |
| `python3 scripts/nagare.py benchmark --documents [<case>...] [--jobs <n>] [--agents <file>]` | Measures the reviewers of `nagare verify` with 40 documents, half of them with a planted mistake. Uses the subscription, and only works in the repository |

The ones of `board` and `code` also take `--approved`, after the user said yes to an action that the rules ask about. The ones of `code` take `--folder`, if the repository is not the current folder.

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
- `detect.server` is the address of the service. It finds the connections of the chat, whatever their names are.
- `terminal` has what reaches the service without Nagare: `programs`, such as `gh`, and the `addresses` that `curl` and `wget` may not use. It is only used when the user leaves the chat only with `nagare`.
- An action that is not a deletion but must be blocked, such as a merge, goes in `delete` too.
- The defaults of each service are in `access`, in `config/settings.json`. A new service needs its lines there. `enabled` turns it on or off, and when it is off every action is blocked. `read`, `write` and `delete` accept `allow`, `ask` or `deny`.
- The choices of the user stay on their machine, and never come back to this repository.
- When you change `linear.json` or its defaults, update `config/claude-code.settings.example.json` to match.

## Design decisions to respect

- Code controls the order, the limits and the checks. Agents never decide which step comes next.
- The user has one file of settings, `~/.config/nagare/settings.json`, and it has every field. `config/settings.json` has the defaults and says which fields exist. Put a new setting there, and not in a constant or in another file.
- An update brings new fields and new defaults to the file of the user, and keeps what they changed. It never changes an access rule.
- The access rules are in the settings, and `nagare configure` makes the hooks of Claude Code from them, in its `settings.json`. Claude Code applies the hooks to the chat, and `nagare` runs the same ones before its own actions. If the two files are not the same, `nagare` refuses the action.
- Agents opened by the script read, edit, test and lint only inside an isolated copy of the project. Commits, GitHub, pull requests and Linear belong to the script.
- Every integration with an outside service, such as Linear, Jira or GitHub, goes through the `nagare` command, which checks the hooks before each action. This is the same for the chat and for the workflows. Do not write new code that calls a service without this check. The agents that write code still have no access to any service. The check is in `workflows/engine/gate.py`. Linear, GitHub, `git fetch` and `git push` are behind it. GitHub still uses `gh` inside, but its actions have the names of GitHub's MCP server.
- Without a rule, or if its hook fails, `nagare` refuses the action. An approval of the user never goes over a block.
- Closing the chat is a choice of the user in `nagare configure`, and it starts as no. The connections are blocked by a hook, and the terminal by `permissions.deny` in the same file, because Claude Code separates the commands of a line better than a hook would.
- The git hooks of a project only run in `nagare code push`, which works in a folder of the user. In the copies that agents use, they never run.
- `nagare configure` only works in a terminal, so an agent cannot answer it. Do not add an option that skips the questions.
- When `linear.py`, `github.py` or `git.py` uses a new action, add it to `NEEDS` and to the manifest.
- An agent never changes the user's access settings, which are the hooks and permissions of Claude Code and the settings of Nagare, unless the user explicitly allows that change. `rules/nagare-access.md` says the same to Claude in any project.
- A failed check gets a limited number of corrections, two if the user did not change it, and the second uses a more capable model. After that, the flow stops and calls the user.
- Code written by an agent only runs in the sandbox, also when the script checks it. The script installs the libraries, and only the ones in the approved design.
- The script decides by what it checks itself. The agent's summary is only shown to the user.
- The engine gives an agent the least it needs: a copy of the project, the file tools, one check command, no network and no connections. Nothing in `.git` or `.claude` may change, because it could run outside the sandbox later.
- The script never deletes, forces a push, writes to `main` or `develop`, or makes a repository public. Do not add an action like these without asking the user.
- The script only merges the base and the parts of a feature into its branch `feature/<run>`, with `merge_part` of `github.py`, when `git.mergeParts` is on. It refuses any other branch, the default one, and a commit that it did not check. Only the user merges into the main branch. In the access rules this action is `git_merge_part`, and not `merge_pull_request`, so the user can allow one and block the other.
- A workflow never names the service of the cards. It uses the `Board` of `workflows/engine/board.py`, and `board_factory.py` gives the one in `board.service` of the settings, which starts as Linear. A new board is one module that follows `Board`, one line in the factory, one manifest and its access in the settings. A workflow moves a card to a `Stage`, and `board.states` has the name that the board gives to it.
- The script uses Linear through its official MCP server. The access the user gave in the browser stays in `~/.config/nagare/linear.json`, readable only by the user. Never print it, log it or pass it to an agent.
- What a run used goes in comments of the cards, and never in their text, because the script compares that text with the approved spec. The note that the value is an estimate stays next to the number.
- With `git.featureBranch`, the parts of a feature go to the branch `feature/<run>`, and one last pull request takes the whole feature to the main branch. This choice and the one of `git.mergeParts` are saved in the result of `read-card` when the run starts. A run from before has nothing there, and its parts go to the main branch. `bugfix` has one pull request, so it does not use it.
- A branch is created on GitHub with `create_branch` of `github.py`, which has the check of the access rules. It leaves a branch that exists as it is.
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
- The script chooses the agent of each task, in the table of the settings, which is `agents` and `tasks`. An agent never chooses a model. A new call says its kind of task, and a new kind goes in `TASKS`, in the table and in its README.
- A document is verified by an agent that did not write it, in a new call and with another model when the script knows the author. This choice is in `reviewer` of `roster.py`, and not in `TASKS`. Without another model, it refuses to start.
- The reviewer of a document only reads, and never approves. The script shows every problem it gives, also one with a quote that does not exist.
- In a workflow, every spec, design, split and change to the spec is verified before something is created from it. The loop is in `workflows/engine/review.py`, and the script counts the rounds. This is the exception to "the script decides by what it checks itself": the opinion of the reviewer can block a document, and never approve it.
- Only the user accepts a problem that is left, with `nagare answer`, and only after the corrections ended. Do not add a setting or a way around it.
- The lock in `require` of `review.py` compares the text in use with the one that was verified. A new step that creates something from a document calls it first. The verified text cannot have anything that the settings change, such as a model.
- Each step that verifies appears, by its title, in the table of the README of its workflow. A test checks it.
- The settings can change who does a task and the limits, and never the isolation or the approvals.
- There is one entry point, the `nagare` command in `scripts/nagare.py`. A new action is a subcommand, not another script. The exception is a tool that serves only one skill, such as `draw.py` in `skills/nagare-diagram/`: it stays in the folder of the skill, and uses only the Python standard library.
- In a skill, write `{{nagare}}` where the command goes. The installation replaces it with the real path.
- A diagram only appears when the user asks. The chat says what is in it, and the code decides the places.
- There is one adapter per agent tool, in Python, in `adapters/`.
- The command draws the progress of a run, in `workflows/engine/progress.py`, and the chat only copies it. The output has no colors and no cursor movement. The description of a step names who acts first: the script, an agent or you.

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
- The chat is only told when a step ends, so the progress inside a step does not appear live. A step with an agent can take 30 minutes.
- Nobody knows the total of steps before the feature is split in parts. Until then the bar has no end and the total is "at least", so it does not say how much is left.
- `progress.py` knows the step that creates the others by its name, `split`. A new workflow that does it in a step with another name would show a total that grows.
- The bar counts steps, not time. It also goes back when a step has to be done again.
- The chat copies the progress, so it can still leave it out or change it. The titles and descriptions of the steps are in English.
- The progress shows only the first lines of a failure. The whole text is in the question, if the corrections run out, and in the state of the run.
- A diagram shows what the chat understood. It can be different from the code, and it does not change when the code does.
- After the user edits the Excalidraw file, the image stays as it was. They have to export a new one there.
- The image is an SVG, because Python alone cannot draw text in a PNG. Some programs do not show it.
- The diagrams run with the Python of the machine where the chat is. On Windows, it may not be installed.
- The size of the text in a diagram is an estimate, so a box can be wider than its text.
- `nagare-rules-check` depends on `/doctor prompt-audit`, which belongs to Claude Code and can change in an update. Only the user can start it.
- `nagare-ai-text` is often wrong, both ways. Its result is a hint and not a proof, and must not be used to accuse anyone.
- The signs in `nagare-ai-text` change with each new model, so the list gets old, and nothing warns about it. The ones in Portuguese were not measured.
- With `git.mergeParts`, the user only sees the code in the last pull request. A mistake in an early part is found after other parts were built on it.
- The script does not wait for the CI of the project before it merges a part. It only trusts its own check.
- After an update that brings a new action, such as `git_merge_part`, the hooks of the user do not have it yet. Nagare asks for it in each run, until the user runs `nagare configure` again.
- A link in a card is ignored in the comparison with the approved spec when its text and its address are the same words.
- If the main branch changes during a long feature, the last pull request can have conflicts. The script does not bring those changes to the branch of the feature.
- The weak points of `add-feature` and `bugfix` are in the README of each one. The benchmark does not cover them yet.
- The weak points of the table of agents are in `config/README.md`.
- An empty list of the reviewer does not prove that a document is good.
- Outside the workflows, only a rule for the chat asks for a verification of a plan or a PRD. Nothing stops a chat that forgets it.
- The verification in the workflows costs more time, money and questions in every feature. Its weak points are in the README of `new_feature`.
- The author of a spec is what the chat says in `--author-model`. Without it, the script only guarantees a separate call.
- The loop was tried with fake agents. It has not run on a real project yet.
- Outside a workflow, `nagare verify` does not know the problems of an earlier call, so it can repeat one that was already answered.
- The reviewer only sees what was committed in `--project`. It can call false something that is true in a change without a commit.
- The folder of the verifications keeps the documents as plain text, and is never cleaned.
- The weak points of the benchmark are in `benchmarks/README.md`, and the ones of the measure of the reviewers in `benchmarks/documents/README.md`.
- When the reviewers were measured, Sonnet blocked 2 of 20 good documents for too little, which is the limit that we accepted. The same complaint can be grave in one call and a warning in another.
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
- What the user merged is only checked as a whole at the end, and in the main branch only after the last merge. If that fails, the user fixes it on GitHub, because no agent works after the last merge.
- The run ends when the card goes to Done. Cards left for later stay open under it.
- The script calculates the level of a part from what an agent says about it. It does not know if the answers are wrong, or if a part is too big. The user only sees it in the list or in the pull request.
- With the home folder closed, a write outside the copy may seem to work, but the file is thrown away. This can confuse an agent.
- What a used-up subscription looks like was inferred from the format of its events. It has not been seen in a real run.
- A call that passes the time limit records no usage, so the spending total is lower than the real one, also in the comments of the cards.
- The dollars are an estimate of Claude Code. With a subscription, they are not what the user pays.
- An agent call that was interrupted is repeated, and what the lost call used may not be recorded.
- The state folder keeps the spec, errors and answers as plain text. Only the user's account can read it, but it may hold private data.

- Hooks are not a full barrier: a terminal command such as `gh` or `curl` bypasses an integration's hook. Credentials need minimal access too.
- In the chat, the hooks depend on the name of the connection. `nagare configure` finds the names that `claude mcp list` shows. Another name, such as the code that the desktop app uses, has to be typed, and a name that changes later is not covered, without a warning.
- The rules were tried once in the real Claude Code, with a fake Linear: allow, ask, block and a hook that fails. They were not tried with the real connection, in the desktop app, or on Windows.
- The request for a click before an edit of a `settings.json` was not tried in the real Claude Code. A terminal command can still change the file.
- Nagare obeys the hooks because its own code runs them. Only the tests in `tests/test_gate.py` stop new code from going around the check, and they look for the usual ways.
- `nagare` only reads the `settings.json` of its installation. It does not see hooks or blocks in other settings, such as the ones of a project or of a company.
- A mistake in the file of settings stops every command that needs it, and not only the part that is wrong. The message says which field it is.
- If the user chooses a value that is equal to the default, an update does not see that it was a choice, and may replace it.
- The user has to run `nagare configure` after changing an access rule by hand, because the hooks are a copy.
- After an update, a new action in a manifest stays as "ask" until the user runs `nagare configure` again.
- After the first update with the access rules, no workflow starts until the user runs `nagare configure`.
- When the rule is "ask", the step starts again after the yes. An agent that already worked in that step works again.
- The click for `--approved` depends on a rule that matches the text of the command, like the one of `nagare answer`.
- If the user does not close the chat, it can still use its own connections. They follow the same rules, but do not go through `nagare`.
- A closed chat can only do what `nagare` has a command for, in every project. There is none yet for projects, documents and labels of Linear, nor for issues, reviews and changes to a pull request on GitHub.
- The blocked terminal is not a full barrier. It looks for `gh`, and for `curl` and `wget` with the address in the line. A script, another program or an address in a variable gets through. `git push` is not blocked.
- If the user had the same rule for the terminal before closing the chat, opening it again removes that rule too.
- `nagare board edit` replaces the whole text. An edit that someone made after the chat read the card is lost.
- `nagare code open-pr` does not send the branch, and returns the pull request that the branch already has, without changing it.
- `nagare code show-pr` shows the checks of GitHub Actions and of apps, and not the older kind, called statuses.
- `nagare code` takes the repository from the `origin` of the folder, so it does not open a pull request from a fork.
- `nagare board` uses the names of the configured board for the states and the projects.
- Linear is the only board today. The contract was made from it, so a board such as Jira may still need a change there.
- `board.states` is the same for every project. A team with other names of states stops the run. After a change of `board.service`, the user has to change the names too.
- A run does not save which board it began with. If the user changes the board in the middle, it looks for the card in the new one.
- GitHub is not behind a contract like the board. The workflows still name it.
- GitHub's MCP server does not let a program register itself, so using it needs an OAuth app or a token of the user. It also has no action that reads one repository. This is why `gh` is still used.
- `nagare update` downloads Nagare from GitHub without the check, because it is public and has no login.
- `git` in the terminal of the chat does not go through the check. `gh` and `curl` do not either, unless the chat is closed.
- A repository in a folder of this machine needs no rule, because it is not an outside service.
