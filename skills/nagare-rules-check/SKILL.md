---
name: nagare-rules-check
description: Checks if a repository has too many rules for the agent, such as in CLAUDE.md, rules and skills, with the check that Claude Code already has. Use only when the user asks for it, and not on your own.
---

# Too many rules?

Claude Code already has this check: `/doctor prompt-audit`. It reads the instructions that load in the project, and proposes what to cut or fix. Do not do that work yourself, and do not reach it in another way.

1. Only the user can start it. Ask them to type this in a chat opened in the repository they want to check:

   ```
   /doctor prompt-audit
   ```

   If the command does not exist, Claude Code has to be updated: it needs the version 2.1.283 or newer.
2. When the result is in this chat, sum it up in the language of the user: if the rules are too heavy, and the suggestions that help the most.
3. Change nothing until the user chooses which suggestions they want. Show exactly what goes out and what comes in. Be careful with rules about security, deleting, and what only the user may do.

To see which skills are not used and how much each one weighs, the user can also type `/skill-doctor`.
