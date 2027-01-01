# Nagare

Nagare is a personal software factory: a script drives the flow, and coding agents do the work inside each step. This repository is the source. Scripts will later copy or convert its files into each agent tool's configuration folder, so it is not a plugin.

The project is in early design. There is no application code, build, lint or test command yet. Add the commands here when they exist.

Implementation order: first the workflow for a new feature in a new repository, then the hooks (`configure` and the adapters).

## Folder structure

```
nagare/
├── CLAUDE.md                 instructions for agents (this file)
├── README.md                 introduction for people
├── config/                   example of the hooks generated for each agent tool
├── docs/
│   └── research/             software factory research
└── hooks/
    ├── template.json         starting point for a new integration
    └── integrations/         one manifest per service, such as linear.json
```

Planned, not created yet. Create a folder only when its first real file exists:

| Folder | Purpose |
| :- | :- |
| `adapters/` | One adapter per agent tool, in Python. Writes the hooks in that tool's format |
| `scripts/` | Install, configure, update, check, remove and run, in Python |
| `workflows/` | The steps of each kind of task, in Python |
| `skills/` | How an agent does each step well |
| `agents/` | One Markdown file per agent role |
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

## Known weak points

- Hooks are not a full barrier: a terminal command such as `gh` or `curl` bypasses an integration's hook. Credentials need minimal access too.
- The hook filter depends on the connection name. The example assumes `linear`; with another name, no rule matches.
- The example hooks have not been tested in Claude Code, including the final rule for actions outside the list.
