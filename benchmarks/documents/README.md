# Documents to measure the reviewers

Before something is built from a document, `nagare verify` asks another agent to look for mistakes in it. These 40 documents show if that agent can be trusted: does it find a real mistake, and does it leave a good document alone?

There are 20 cases. Each one has the same document twice, and the only difference is one mistake that we put there. The documents are in Portuguese.

## Run it

From the repository:

```bash
python3 scripts/nagare.py benchmark --documents                         # 80 calls, both reviewers
python3 scripts/nagare.py benchmark --documents S1 D2                   # only some cases
python3 scripts/nagare.py benchmark --documents --agents cheap.json     # with other reviewers
```

It uses your subscription. The first run cost about US$ 5.61, by estimate. No call starts after US$ 12, and the first agent that fails stops everything, so an error never looks like "no problems".

Everything is saved in `~/.local/state/nagare/reviewers/`. Then a person reads the report, because the script cannot tell if the reviewer saw the planted mistake or complained about something else.

## How to count

- A defect is **found** if the planted mistake itself is marked as grave or as a decision of the user. A warning does not count.
- A good document is **blocked** if anything in it is marked that way.
- If the complaint about a good document is right, the document was not good. Fix it and measure it again.

The goals were set before the run:

| Reviewer | Find | Block at most |
| :- | :- | :- |
| Sonnet, in all 20 cases | 16 defects, and at least 3 in each type | 2 good ones |
| Opus, in the 10 specs and bug reports | 8 defects | 1 good one |

Opus read the designs and the splits too, but they do not count for it, because Opus wrote them.

## The cases

| Case | Document | Planted mistake |
| :- | :- | :- |
| S1 | Spec of an address book | Contradiction |
| S2 | Spec of a calculator | Outside the request |
| S3 | Spec of a link shortener | Gap |
| S4 | Spec of a summary of expenses | Gap |
| S5 | Spec of a word counter | Contradiction |
| S6 | Spec of two options for the word counter | False claim about the project |
| B1 | Bug when reading a file | Gap |
| B2 | Bug in the number of a task | Contradiction |
| B3 | Bug in the count of ignored lines | False claim about the project |
| B4 | Bug in the count of visits | Outside the request |
| D1 | Designs of the calculator | Outside the request |
| D2 | Designs of the link shortener | Contradiction |
| D3 | Designs of the task list | Gap |
| D4 | Designs of the summary of expenses | Contradiction |
| D5 | Designs of the two options | False claim about the project |
| P1 | Split of the link shortener | Gap |
| P2 | Split of the summary of expenses | Gap |
| P3 | Split of the task list | Outside the request |
| P4 | Split of the calculator | Contradiction |
| P5 | Split of the two options | False claim about the project |

Each folder in `cases/` has `case.json`, which says what was planted, `request.md` with the request or the approved spec, `good.md` and `defect.md`. A split also has `design.md`. `projects/` has the small projects that some documents talk about. Three of them have a bug on purpose, so do not fix them.

## The first run

2 January 2027, with the code and the skill of commit `275c393`. The answers are in [`first-run/answers.json`](first-run/answers.json), and the ones that block are easier to read in [`first-run/report.md`](first-run/report.md).

| Reviewer | Planted mistakes found | Good documents blocked | Cost |
| :- | :- | :- | :- |
| Sonnet | 20 of 20 | 6 of 20: D2, D4, P2, P4, S2, S4 | US$ 2.10 |
| Opus | 20 of 20 | 1 of 20: P4 | US$ 3.51 |
| Opus, only specs and bug reports | 10 of 10 | 0 of 10 | |

Both found every mistake. Opus met its goals. **Sonnet did not meet the one of the good documents.**

Some of the good documents were not good. These four complaints are right. The ones about D4 and D2 were tested with the real libraries:

- **P4:** the design turns off Python's limit for very long numbers, and no part of the split does it. Both reviewers saw it.
- **D4:** the spec refuses an option that does not exist, but `argparse` accepts `--m` as `--mes` by default, and no design says so.
- **D2:** the spec wants the saved address unchanged in `Location`, but Flask rewrites it. `http://Example.com/{a}` becomes `http://example.com/%7Ba%7D`.

- **S4:** the spec does not say what to do with a quote that is never closed, or with spaces around a date or a value. This changes the totals.

The user decided that the other two should be only warnings:

- **S2:** the request says that nothing may be written to the computer, and the spec only leaves out the history.
- **P2:** the split puts the tests in `tests/`, and the design puts them beside the program.

So Sonnet was wrong about 2 of the 16 documents that were really good.

Both versions of D2, D4, P4 and S4 were corrected after this run. The text that was measured is in commit `b837e46`. D4 and P2 still use the old spec of S4 as their approved spec, so that the result of P2 stays valid.

## The second run

The same day, only with D2, D4, P4 and S4, after the corrections. The answers are in [`second-run/`](second-run/report.md).

| Reviewer | Planted mistakes found | Good documents blocked | Cost |
| :- | :- | :- | :- |
| Sonnet | 4 of 4 | 0 of 4 | US$ 0.44 |
| Opus | 4 of 4 | 0 of 4 | US$ 0.66 |

With these four in the place of the old ones, Sonnet blocked 2 of 20 good documents (S2 and P2), and Opus none. **Both met their goals, but Sonnet is exactly at its limit.** It is also not constant: it complained about the folder of the tests in P4 in both runs, once as grave and once as a warning.

## Weak points

- We planted the mistakes, one in each document, and they are clear. A real one can be harder to see. 20 of 20 does not promise the same in real work.
- There are few cases: one more or one less changes the result by 5%. The same document can also have another answer each time, and this was measured once.
- The two versions are almost equal, so this says little about a document with many problems.
- Four of the 20 documents that a person approved had a mistake. There may be others that no reviewer saw.
- One person reads the answers and decides what counts, and knows what was planted.
- Claude wrote the documents, and the reviewers are also Claude. They can have the same blind spots.
- There is no PRD and no plan here, and `nagare verify` accepts both.
- If the skill is adjusted by looking at these documents, a better result here proves nothing. Measure it with new ones.
- The repository is public, so a future model may have seen these documents and the answers.
