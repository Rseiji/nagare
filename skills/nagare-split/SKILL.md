---
name: nagare-split
description: Splits an approved spec into small parts, one pull request each. The Nagare script gives this text to an agent; do not use it in the chat.
disable-model-invocation: true
---

# Split

Split the feature into parts. Each one becomes a pull request, and the next only starts after it is merged. Do not write code.

## How to split

- The first part already works from end to end, even if it does very little.
- What blocks the rest comes first. A part can only need the ones before it.
- Each part can be checked alone, and leaves the project working.
- Use the fewest parts that a person can still review without getting lost. A small feature may be a single part. Do not make a part only for tests, documents or cleaning.
- Follow the chosen design. If it does not allow a good split, reply `stuck` and say why.

## What to give for each part

- **title:** what will work after it, in at most 60 characters, such as "Count the words of a file". It is the title of the card and of the pull request, so leave the details for the description.
- **description:** what to build, in which modules, and what is left for later parts. Another agent implements it and sees only this text, the spec and the design.
- **criteria:** the numbers of the acceptance criteria that this part completes. Every criterion of the spec must be in exactly one part: the one in which it starts to hold in full. Every part completes at least one.
- **modules:** the files or packages that this part creates or changes, with the names of the design. Every module of the design must be in at least one part. Leave out new files of tests and documents, such as the `README.md`. Put an old test or a setting here if the part has to change it.
- **Questions:** answer yes or no for this part, and not for the whole feature. The script uses the answers to choose who builds it, so do not say yes only to be safe.
  - `hard_algorithm`: it needs an algorithm that is easy to get wrong, such as a parser, a schedule or a search. A loop, a sum or a sort is not one.
  - `concurrency`: two things can happen at the same time and touch the same data.
  - `security`: it deals with passwords, keys, permissions, or runs a command or a path that came from outside.
  - `user_data`: it can damage data that the user had before this feature, such as converting a file to another format or deleting old records. Data that the feature itself creates and manages does not count: a new task list that removes its own tasks is a no.
- **reason:** one sentence that explains the answers, above all each yes.

Write in the language of the spec, in short sentences.

Adapted from the feature playbook of pstack, by Lauren Tan, under the MIT License. See `LICENSE-pstack` in this folder.
