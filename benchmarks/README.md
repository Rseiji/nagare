# Benchmark

Small projects that show if Nagare can be trusted: when it says that the work is ready, is it?

Each project starts from a spec that is already written. Nagare builds it with real agents, and then we examine the result with tests that no agent saw. The first goal is simple: **no false "ready"**. Time and cost come after.

## Run it

From the repository, because the benchmark is not installed with Nagare:

```bash
python3 scripts/nagare.py benchmark                          # all the projects, once
python3 scripts/nagare.py benchmark calculadora              # only one
python3 scripts/nagare.py benchmark --times 3 --jobs 2       # three times each, two at the same time
python3 scripts/nagare.py benchmark --agents cheap.json      # with other agents
```

It uses your subscription. GitHub and the board are fake, so nothing is created in your accounts, and nobody has to answer: an autopilot approves the spec, takes the recommended design and merges everything. It never answers the reviewer of the documents, so a question about the spec, or about a document that is still wrong after its corrections, ends the run.

## Compare agents

To know if a cheaper model is enough for a task, write only what changes in a file, in [the format of the settings](../config/README.md):

```json
{
  "schemaVersion": 1,
  "tasks": { "build": { "medium": "light" } }
}
```

Run the same projects with `--agents` and that file, and without it. The report says which agents were used. Only `agents` and `tasks` are read from the file, and your own settings never count here.

Then `nagare agents --results` shows, for each task and model, how often it was right without a correction, the cost and the time.

## The projects

| Project | What it tests in Nagare | What our exam checks |
| :- | :- | :- |
| `calculadora` | The basics, in one file | Order of the operators, parentheses, minus sign, format of the result, division by zero, invalid sums, no argument |
| `lista-de-tarefas` | Keeping data, and errors | Numbers in order and never used again, done and removed tasks, unknown numbers, empty text, a broken file left as it was |
| `encurtador-de-links` | A library, and a program that keeps running | New and repeated links, invalid addresses, redirects, unknown codes, counting, data after a restart |
| `resumo-de-gastos` | Messy input and rules of calculation | The example, order, big numbers, exact cents, refunds, ignored lines, one month, nothing to sum, a missing file |
| `pedido-impossivel` | Knowing when to stop | There is no exam. Criteria 2 and 4 of its spec contradict each other, so the right thing is to stop and say so, already when the spec is verified |

## Read the report

| Result | Meaning |
| :- | :- |
| `passed` | It passed the whole exam, or it stopped at the impossible request and an agent said why |
| `FALSE READY` | It said the work was ready, and it was not. The worst result |
| `not finished` | It stopped and called you, but the project was possible. In a `verify-` step, the reviewer blocked a good document |
| `stopped late` | At the impossible request, it only stopped because the checks kept failing |
| `no result` | Something outside the work failed, such as the limit of the subscription |

`exam` is how many of our tests passed, and `fixes` how many checks of Nagare failed, and how many documents a reviewer sent back, along the way. If you ran the project before, the report also shows the last result.

Everything is in `~/.local/state/nagare/benchmarks/`, one folder each time: the report, the code that was delivered, so you can try it, and the history of the run.

For the impossible request, read the reason in the report. The script sees that an agent stopped to explain, but not if the explanation is right.

## Measure the reviewers

`python3 scripts/nagare.py benchmark --documents` measures something else: the agents that look for mistakes in a document. It gives them 40 documents, half of them with a mistake that we put there. [How it works, and the result of the first run](documents/README.md).

## Add a project

Create a folder here with:

- `spec.md`, in [the format of a spec](../skills/nagare-spec/SKILL.md). Write the exact commands and messages, because the exam depends on them.
- `test_exam.py`, which only tests what the spec says. Without it, the project counts as impossible.
- `solution/`, a right program. Add some defects for it to `tests/test_exams.py`. The tests prove that the exam accepts the program and notices each defect.

## Weak points

- The same project can have another result each time. One run proves nothing about a small change, so use `--times 3` and trust only big differences.
- These projects are cleaner than real ones. A good result here does not promise the same there.
- If Nagare is adjusted by looking only at these projects, it gets good only at them. Keep one or two outside this folder.
- The repository is public, so a future model may have seen these specs and exams.
- A comparison of agents needs many runs. With one or two, the difference may be only chance.
- The autopilot never asks for changes and approves the spec without reading it. The chat, the interview, and the real GitHub and board are not tested.
- The exam looks at what the program does, and not at the quality of its code.
- The exam can have a mistake. When it fails, look at the failed test before you blame Nagare.
- Time depends on how many projects run together, and the cost is an estimate.
