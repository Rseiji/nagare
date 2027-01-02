# Which agent does each task

[`agents.json`](agents.json) says which model does each kind of task. The script only looks it up. No agent chooses a model.

## Change it on your machine

Create `~/.config/nagare/agents.json` with only what you want to change. An update never touches this file:

```json
{
  "schemaVersion": 1,
  "tasks": {
    "fix": "strong",
    "build": { "medium": "strong" }
  }
}
```

`nagare agents` shows the table in use and where each line comes from. A change is used from the next step, also in a run that already started.

## The fields

| Field | What it is |
| :- | :- |
| `schemaVersion` | The version of this format. It is `1` |
| `agents.<name>.model` | The model, as Claude Code knows it, such as `opus` |
| `agents.<name>.stronger` | The agent that takes over in the second correction. `null` means that there is none, and the same one tries again |
| `tasks.<task>` | The agent that does the task. In `tests` and `build` it can be one agent for each level |

An agent that you define again needs both fields, and replaces the old one. You can also create a new one and use it in `tasks`.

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

The levels are `simple`, `medium` and `complex`. Each part gets one when the feature is split.

## When something is wrong

The script checks both files before it creates a run and before each step. With an unknown task, level, field or agent, it stops and says where, and nothing is spent. A model that does not exist is only found out in the first call that uses it.

## What cannot be changed here

The isolation, the tools, the network, the spending limit, the number of corrections and what needs your approval. They belong to the engine.

## Weak points

- The level of a part still comes from the agent that splits the feature. In the runs saved so far, it was always `medium`.
- The script does not know if the `stronger` agent is really more capable. It trusts the file.
- A name such as `opus` points to the newest model. Results of different months may not be comparable.
- The model written in the card of a part is the one of that moment. It does not change if you change the file later.
- If a new version removes a task that is in your file, the script stops until you correct it.
- The benchmark always uses the table of the repository, and ignores yours.
