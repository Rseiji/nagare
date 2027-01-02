# Linear and GitHub

Use Linear cards and GitHub pull requests through the `nagare` command, which checks the access rules of the user before each action:

- `{{nagare}} board`: find, show, create, edit, move or comment on a card.
- `{{nagare}} code`: send the branch, open a pull request or show one. Use `--folder` with the path of the repository.

Add `--help` to see how to use each one.

- If an action is refused, stop and tell the user. Do not look for another way.
- If the command has no way to do what the user asked, say so, and ask before using another connection, a script, `gh` or `curl`.
- If Nagare is not configured, tell the user to run `{{nagare}} configure` in a terminal. Only they can answer it.
