---
name: nagare-spec
description: How to interview the user and write a short spec with acceptance criteria that can be tested. Used in the chat by nagare-feature.
---

# Spec

Turn a request into a short spec that the user approves before any code exists.

## Interview

Read the card first and do not ask what it already answers. Ask only what changes the result, a few questions at a time, and suggest an answer when you have one. You need to know:

- what bothers the user today, and who will use the feature;
- what it does, with one real example of input and output;
- what stays out;
- if the project already exists, what works today and has to change, and what must stay the same;
- which technology is already decided, and any limit such as cost, speed or privacy.

Do not fill a gap with a guess. If the user has no opinion, suggest something, and write it in the spec as decided only after they agree.

## Format

Use the user's language. Keep this order, with exactly five `## ` sections, because the script reads them by position:

```markdown
# Name of the feature

## Problem
What bothers the user today, and who it is for.

## What is in
What the feature does, with the example.

## What is out
What nobody should add later.

## Acceptance criteria
1. One result that can be checked.
2. Another one.

## Technology and limits
What is already decided.
```

## Acceptance criteria

Another agent writes a test for each one, and it sees only the spec. So each criterion needs a situation, an action and an exact result.

| Vague | Can be tested |
| :- | :- |
| The command is easy to use | Without arguments, the command prints how to use it and ends with code 2 |
| It is fast | A file with 10,000 lines takes less than 2 seconds |
| It handles errors | If the file does not exist, it prints "file not found" and creates nothing |

Refuse a vague criterion, even if the user wrote it: explain why in one sentence and suggest a version that can be tested. Include what happens when something goes wrong, not only when it works.

Keep the spec to about one page. If it does not fit, suggest splitting the feature into more than one card.
