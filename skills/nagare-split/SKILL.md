---
name: nagare-split
description: Splits an approved spec into small parts, one pull request each. The Nagare script gives this text to an agent; do not use it in the chat.
disable-model-invocation: true
---

# Split

Split the feature into parts. Each one becomes a pull request that a person reviews, and the next only starts after that person merges it. Do not write code.

## How to split

- The first part already works from end to end, even if it does very little.
- What blocks the rest comes first. A part can only need the ones before it.
- Each part can be checked alone, and leaves the project working.
- Use the fewest parts that a person can still review without getting lost. A small feature may be a single part. Do not make a part only for tests, documents or cleaning.
- Follow the chosen design. If it does not allow a good split, reply `stuck` and say why.

## What to give for each part

- **title:** a short sentence that says what will work after it.
- **description:** what to build, in which modules, and what is left for later parts. Another agent implements it and sees only this text, the spec and the design.
- **criteria:** the numbers of the acceptance criteria that this part completes. Every criterion of the spec must be in exactly one part: the one in which it starts to hold in full. Every part completes at least one.
- **level:** which model does the work.
  - `simple`: one module, a clear path and no decision to make.
  - `medium`: more than one module, or cases that need care. Use it when in doubt.
  - `complex`: concurrency, a difficult algorithm, security, or a mistake that would be hard to notice.
- **reason:** why this level, in one sentence.

Write in the language of the spec, in short sentences.

Adapted from the feature playbook of pstack, by Lauren Tan, under the MIT License. See `LICENSE-pstack` in this folder.
