---
name: nagare-update
description: Updates Nagare on this machine to the newest version. Use when the user asks to update Nagare, or to bring their new commits of Nagare to this machine.
---

# Update Nagare

1. Run `{{nagare}} update`. It downloads what was merged into `main` on GitHub.
2. Tell the user, in their language, what is new, and the folder of the backup if there is one. If nothing changed, say that it was already up to date.
3. Say that a new chat is needed to use skills that changed.

If the user wants something that was not merged yet, ask for the folder of their copy of the repository and run `{{nagare}} update --from <folder>`.

If the command fails, show the message and stop. Do not copy files by hand, and do not try to get around it.
