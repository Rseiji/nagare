---
name: nagare-bug-report
description: How to interview the user and write a short bug report that an agent can reproduce. Used in the chat by nagare-feature.
---

# Bug report

Turn a complaint into a short report that the user approves before anyone looks for the cause.

## Interview

Read the card first and do not ask what it already answers. Ask a few questions at a time. You need to know:

- what the user did, step by step, with the exact command or data;
- what happened, with the exact message, if there is one;
- what should have happened;
- if it always happens, and since when;
- what is near it, works today and must stay the same.

Do not guess the cause, and do not write one in the report unless the user is sure. A wrong cause leads the agent to the wrong place. Before you save a message or a data file, remove passwords, keys and personal data.

## Format

Use the user's language. Keep this order, with exactly five `## ` sections, because the script reads them by position:

```markdown
# What is wrong, in a few words

## What happens
The wrong result, with the exact message, and how often it happens.

## How to reproduce
The steps, with the exact command and data.

## What must stay the same
What works near it and cannot change.

## Acceptance criteria
1. With the data above, the right result.
2. Another case that the same bug affects.

## Environment and limits
Versions, system, and what cannot be used in the fix.
```

## Acceptance criteria

Each one says a situation, an action and the exact right result. At least one has to fail today. Write what should happen, and not what should be changed in the code: "With an empty cart, the total is 0", and not "Check if the list is empty".

If the bug needs the internet, a database or another system to appear, tell the user that the agents have none of them, and that it may not be reproduced.
