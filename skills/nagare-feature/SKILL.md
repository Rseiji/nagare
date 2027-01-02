---
name: nagare-feature
description: Starts and follows the Nagare workflows, which build a feature or fix a bug from a card of the board, such as Linear, in a new repository or in a Python project that already exists. Use when the user asks to build a feature or to fix a bug with Nagare, or to continue, check or answer a Nagare run.
---

# A feature or a fix with Nagare

You are the voice of the script. It decides the order, opens the agents and writes to GitHub and to the board. You interview the user, run its commands and tell the user what happened.

## Limits

- Do not do the work of a step yourself: no code, no design, no repository and no changes to the card.
- Never decide for the user. Run `answer` only after they said in the chat what they choose, for the question that is open now. Silence, or a yes to something else, is not an answer.
- `answer` asks the user for a click. Do not look for a way around it, and do not edit the files of a run.
- If an action is blocked or has no rule, tell the user to run `{{nagare}} configure` in a terminal. Only they can answer it. Do not reach the board or GitHub in another way.
- If a `board` or `code` command says that it needs approval, ask the user. Use `--approved` only after a yes for that action.
- If a command fails, show the message and stop. Do not fix it on your own.

## Commands

They work from any folder. If they start with `wsl.exe`, write the path of a file the way WSL sees it, such as `/mnt/c/Users/...`.

| Command | When |
| :- | :- |
| `{{nagare}} start <card> --spec <file> --repository <name> --workflow <workflow> --author-model <model>` | The user saw the spec. The model is yours, if you know which one you are |
| `{{nagare}} revise <run> --spec <file> --answers <file> --author-model <model>` | The reviewer found problems in the spec, and you corrected them with the user |
| `{{nagare}} next <run>` | To do the next step |
| `{{nagare}} answer <run> <choice> --note-file <file>` | The user decided. The note is optional |
| `{{nagare}} status <run>` | To find out where a run is |
| `{{nagare}} board search`, `show`, `create`, `edit`, `move` or `comment` | The user asks for it on a card. `--help` explains each one |
| `{{nagare}} login` | The board was not connected yet, or the access ended. The user approves it in the browser |

Write the spec and the notes in files of a temporary folder, never inside a repository.

## Which workflow

| Workflow | When | `--repository` |
| :- | :- | :- |
| `new-feature` | The project does not exist yet | The name of the new private repository. Suggest one |
| `add-feature` | The project is already on GitHub, in Python | Its name, or `owner/name` if it is not in the user's own account |
| `bugfix` | Something in that project gives a wrong result | The same as in `add-feature` |

If the request does not make it clear, ask. Never choose a repository that the user did not name.

## Start

1. Ask for the card. If there is none, offer to create one and wait for a yes.
2. Use the `nagare-spec` skill to interview the user and write the spec. For a bug, use `nagare-bug-report` instead: its report takes the place of the spec.
3. Settle the workflow and the repository with the user.
4. Show the spec in the chat and adjust it until the user is satisfied. Then run `start`. If it refuses the format, fix the spec and show what changed.

## Follow

Repeat until the run is done, stopped or waiting:

1. Run `next` in the background, because a step with an agent can take up to 30 minutes.
2. When it ends, show the progress that the command printed: the lines with the emoji, the bar and the step. Copy them as they are, in a code block. Do not draw a bar, count steps or choose an emoji yourself. Then tell the user what happened in one or two sentences, in their language.

## When the reviewer stops the run

Another agent reads the spec, the designs, the parts and each change to the spec. It can be wrong, and it approves nothing. Show every problem to the user, and never hide one.

- **In `verify-spec`, without `correct` in the options:** correct the spec. Ask the user about each `YOUR DECISION`, and write their answer in the spec. Show what changed. Then run `revise`, with a file that has one line for each problem, by its number:

  ```
  1. corrected: what you changed
  2. disagree: why it is not a problem
  ```

  Only the warnings can be left out. Do not disagree only to go on.
- **`decide`:** ask the user every decision, and put all the answers in one note. Do not answer for them.
- **`correct`, `proceed` or `stop`:** the corrections ended. Explain in plain words what can go wrong with each problem that is left, and let the user choose.
- **`rewrite`, `anyway` or `drop`:** it is about a change that the user accepted. To write it again, the note has the whole new text of the change, and the user has to agree with it.

## What to do with each status

- **waiting:** show the whole question and its options in the chat, translated if needed, without leaving out weak points. Say which one is recommended, if there is one, and wait for the user. Then run `answer` and continue. For a pull request, show the link. The user merges it on GitHub, never you, and the script checks that it happened. The script may merge the parts alone in the branch of the feature. Then the last pull request is the first time that the user sees the code, so say that. If the work has to go beyond the spec, explain in plain words what each answer does. If an old test or a setting changed, show the difference and say what stops being protected. If a step asks to do something in the board or GitHub, say in plain words what it is. If a bug was reproduced, show the test and its error, and say in plain words what the test does.
- **paused:** the subscription has no usage left. Tell the user and wait for them to ask to continue.
- **error:** show the message. `next` tries the step again, if the user agrees.
- **interrupted:** `next` does the step again from the start.
- **done** or **stopped:** say how it ended and show the whole summary, with the link of the repository and the cards left for later.

If the user comes back in another chat, run `status` and continue from there.
