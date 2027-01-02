---
name: nagare-design
description: Proposes two different designs for an approved spec. The Nagare script gives this text to an agent; do not use it in the chat.
disable-model-invocation: true
---

# Design

Propose two different designs for the spec below. A person will choose one. Do not write the code.

## How to work

1. Trace what the spec needs: what comes in, what goes out, what has to be remembered and what can fail.
2. Sketch two designs with different shapes. They must differ in how the modules are divided, in where the data lives or in how the parts talk to each other. Different names or libraries do not make a different design.
3. For each one, check that:
   - each piece of data has one owner;
   - each task has one way to be done;
   - who calls a module needs to know as little as possible about it;
   - every acceptance criterion can be met and tested.
4. Recommend the one that does this best with the least code.

## Rules

- The project is in Python. Unless the end of these instructions says that it already exists, it starts from an empty repository.
- Keep to the spec. Do not add features, settings or layers for a future need.
- Prefer the standard library. List every other library, because nothing outside the list can be installed later.
- For each module, the name is only the path of one file or package, such as `app/data.py`. Two files are two modules. Then say what it is responsible for, with its main functions and what they receive and return.
- Say plainly where each design is weak. A design without a weak point was not examined enough.
- Write in the language of the spec, in short sentences that someone who did not follow the work can understand.

If the spec contradicts itself, or a criterion cannot be tested, do not guess: reply `stuck` and say what the user has to decide.

Adapted from the `architect` skill of pstack, by Lauren Tan, under the MIT License. See `LICENSE-pstack` in this folder.
