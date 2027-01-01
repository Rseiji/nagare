# Nagare

Nagare is a local setup for working with coding agents. You define what an agent may do in each service once, and Nagare writes those rules in the hook format of each agent tool, starting with Claude Code.

**Status:** early design. Nothing here is ready to install.

## How it is meant to work

1. Each service has one file in `hooks/integrations/`, with its actions grouped into read, write and delete, plus default permissions.
2. `configure` will read those files and ask which permissions you want to change.
3. One adapter per agent tool will write the final hooks on your machine.

## Folders

- `docs/research/`: research on software factories.
- `hooks/integrations/`: one file per service.
- `hooks/template.json`: starting point for a new integration.
- `config/`: example of the generated hooks.

Planned: `adapters/`, `scripts/`, `agents/`, `skills/`, `workflows/` and `instructions/`.
