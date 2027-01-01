# Software Factory: context and research

Last updated: 2027-01-01. Translated from the Portuguese original kept in Google Drive.

Nagare is the name of the software factory and of its Linear project. The proposed direction is a plain script that drives the flow, with one agent at a time doing the implementation and most of the investment going into verification. This document holds the research, the decisions and the open questions. The backlog lives in the Nagare project in Linear.

## Decisions

| Date | Decision | Status |
| :- | :- | :- |
| 2027-01-01 | Keep context and research in the development folder in Google Drive | Decided |
| 2027-01-01 | Use the Nagare project in Linear for the factory's information and backlog | Decided |
| 2027-01-01 | Flow in code, one agent at a time, no parallelism in v0 | Proposed, pending approval |

## Where things live

- **Google Drive:** research, cases, decisions and the reasons behind them.
- **Linear:** backlog, priorities and task progress.
- **Repository:** code, specs, AGENTS.md and the documentation agents need to read.

This split is a proposal. It avoids keeping the same information in two places.

## Main cases

### Stripe: Minions

The flow is defined in code and alternates fixed steps, such as lint and push, with agent steps, such as implementing and fixing failures. Each run happens on an isolated machine. There are at most two CI rounds before the task goes to a person. The company reports 1,300 merged PRs per week, all human-reviewed, but publishes neither failure rate nor cost.

**What to adopt:** flow in code, a limit on attempts, per-subfolder rules and few tools per agent.

Sources: [part 1](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents) and [part 2](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2).

#### Deep dive: blueprints

A blueprint is a flow defined in code, like a state machine. It sets the order of the steps, and each step is one of these types:

- **Deterministic step:** ordinary code, no LLM. Examples: running linters and pushing.
- **Agent step:** an LLM works in a loop with tools. Examples: implementing the task and fixing CI failures.

The order of the steps is deterministic, but the outcome of the agent steps is not. A blueprint therefore combines workflow and agent. Stripe points to three gains: lower token and CI spend, fewer opportunities for error, and more control over the context and tools of each step. It publishes no numbers for these gains. Teams can create their own blueprints, for example for code migrations.

#### One-shot execution

The intent is to go from the request to a PR ready for review, with CI passing and no interaction along the way. Human review stays at the end. After the second CI round, the branch goes back to the person responsible. According to Stripe, even an incomplete result is usually a good starting point.

#### Guidelines for Nagare

Simple fixes can be fully delegated to the machine, up to opening the PR, with these safeguards:

- **Limit on attempts:** once it is reached, the task goes to a person, with the failure log.
- **Protected tests:** in a fix, the agent does not change existing tests without approval. If it concludes that a test is wrong, it stops and explains why.
- **Blocking in code:** a deterministic step checks the changed files and stops changes to existing tests, CI configuration and verification scripts. The rule does not rely on the prompt alone.
- **Human review:** remains mandatory on the PR during v0.

Test protection is a Nagare guideline. The Stripe articles do not address this point.

**To study:** which tasks are simple enough for one-shot, and how the flow recognizes them.

### OpenAI: harness engineering

A single, huge AGENTS.md did not work. It was replaced by a map of about 100 lines that points to a versioned docs folder. Linters and structural tests enforce the architecture. The team grew from 3 to 7 engineers and reports about 1,500 PRs in five months. The text warns that the result depends heavily on that repository's structure.

**What to adopt:** short instructions, versioned plans for complex work, and lint messages that tell the agent how to fix the problem.

Source: [Harness engineering](https://openai.com/index/harness-engineering/).

#### Evidence produced by the agent

From a single request, the agent reproduces the bug, records a video of the failure, implements the fix, validates it in the application and records a second video with the problem solved. It then opens the PR and responds to reviews. It only calls a person when the decision requires judgment.

Screenshots, page state, logs and metrics serve the agent itself, to reproduce and validate. The article does not say who watches the videos, whether they are attached to the PR, or what a bug report looks like.

#### Error reporting in Nagare

How a task's errors are shown to a human is a requirement of the factory. Whoever receives the report must understand the problem without reading the whole log or redoing the investigation. Proposed content for when a task stops before the end:

- **Summary:** what was requested, at which step it stopped and which decision is missing.
- **Evidence:** a video or screenshot when there is an interface, and the command output otherwise.
- **Reproduction:** the command or the steps to see the failure.
- **Attempts:** what the agent tried and why it did not work.
- **Hypothesis and next step:** the likely cause, labeled as a hypothesis, and the agent's suggestion.

For completed fixes, the PR shows the before and after.

### StrongDM: Software Factory

Nobody writes or reviews code. Validation uses end-to-end scenarios kept out of reach of the implementing agent. The company suggests spending at least US$1,000 per day in tokens per engineer and does not publish a defect rate. An analysis published by Stanford points to the risk of an AI evaluating code produced by the same class of model.

**What to adopt:** acceptance scenarios hidden from the implementer. **What to avoid:** giving up human review.

Sources: [StrongDM](https://factory.strongdm.ai/), [Simon Willison](https://simonwillison.net/2026/Feb/7/software-factory) and [Stanford Law](https://law.stanford.edu/2026/02/08/built-by-agents-tested-by-agents-trusted-by-whom/).

### Anthropic: harness for long-running tasks

On the same request, a single agent took 20 minutes, cost US$9 and delivered an app with a broken game. The full harness took 6 hours, cost US$200 and delivered a working game. With better models, the team removed parts of the harness.

**What to adopt:** use a separate evaluator only when the task goes beyond what the model does well on its own, and reassess each piece when the model changes.

Source: [Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps).

### Ledglet: solo developer

Claude Code supervises and Codex implements one issue at a time, from a brief of about 1,000 tokens. In a three-issue experiment meant to spend less, median input tokens were 33.6% higher once the supervisor's cost was counted. A duplicate-posting bug in ledger entries only showed up in real use.

**What to adopt:** a short brief, keeping the same agent while it is being productive, and counting the supervisor's cost.

Source: [How I built an AI software factory](https://dev.to/sharpassembly/how-i-built-an-ai-software-factory-with-codex-and-claude-code-427b).

### Lauren Tan (poteto): pstack and Grok Bot

The central principle is to turn every repeated correction into a rule the code enforces by itself. The order of preference goes from most to least deterministic: architecture, types and lint, tests, formal methods, runtime checks and, last, the agent's judgment. In the talk, she reports 10,926 PRs merged by the team in October 2026, about 227 contributors and a revert rate close to 0.5%. The numbers come from the team itself, and the rate does not count fixes made in later PRs. Routine changes go in without deep human review.

pstack is her open plugin (MIT license), with skills, principles and 22 playbooks. The poteto-mode skill picks the playbook according to the task. She criticizes the term software factory, which she considers too vague.

**What to adopt:** the correction ladder, one playbook per type of task, execution evidence in the PR, and automating only after the cycle of a single change works well. **What to avoid:** copying the whole package, or automatic merging, before having that verification base.

Sources: [pstack](https://github.com/cursor/plugins/tree/main/pstack), the talk [All Code Is Slop (Except Mine)](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine) and [a comment on the term factory](https://taude.xyz/posts/stop-saying-software-factory-start-saying-lint-rule/).

## Update: second half of 2026

No direct successor to the articles on Minions and harness engineering was found. The texts below, from September to December 2026, reinforce the flow in code, verification external to the agent, and human review.

### Stripe: Payment Method Factory (2026-09-30)

More than 100 reusable prompts guide agents in integrating payment methods. Lead time fell from up to six months to two to six weeks. The LLM orchestrator was expensive, slow and sometimes unreliable, and coordination moved to code. Interface tests are still manual.

**What to adopt:** coordination in code, and recording lessons learned to revise the prompts.

Source: [Payment Method Factory](https://stripe.dev/blog/stripes-payment-method-factory-orchestrating-agents-for-repeated-custom-integrations).

### Stripe: agent evaluation (2026-11-19)

Across 69 scenarios, the average score was 78.1%. When all mandatory criteria must pass, it drops to 29.4%. The evaluation does not run the generated integrations.

**What to adopt:** measure fully correct tasks, in addition to the average score.

Source: [Stripe evals](https://stripe.dev/blog/stripe-integration-evals-methodology).

### Amazon: BOBA-Bench (2026-11-01)

The study chains 20 requests per sequence, across 140 Python repositories. Agents complete 95% of isolated requests, but only 51% of the sequences. When judging whether code is correct, they are right 53% of the time. An external error signal, with one round of correction, raises completed sequences to 59%. It is a preprint.

**What to adopt:** hidden tests, run outside the agent's control at every step.

Source: [Built on Broken Assumptions](https://arxiv.org/abs/2611.02207).

### Socket: Instant Software Factories (2026-10-26)

Merged PRs per day rose from 2.2 to about 35. Of the 450 issues closed as fixed, 25 (5.6%) had failures that slipped through. Agents wrote 40 of the 58 PRs that changed CI. The observation lasted less than three weeks, in a single company. It is a preprint.

**What to adopt:** protect the CI configuration, keep a stop button and measure failures after merge.

Source: [Instant Software Factories](https://arxiv.org/abs/2610.36254).

### Electric Twin (2026-11-02)

One dedicated person works with teams of agents. The hypothesis was to merge 80% of PRs without human approval, and automatic merging reached 39% on the backend, with 50% in the best week cited. A security scan showed as passing for a week even though there were vulnerabilities. The numbers come from the company itself.

**What to adopt:** each check confirms that it finished and reports what it covered.

Source: [Electric Twin's software factory](https://www.electrictwin.com/blog/software-factory).

### Industry overview (2026-12-16)

The text cites a study of 655 companies, not yet peer-reviewed. PRs rose 35.7%, resolved issues 13.7% and the time between review and merge 56.1%. Review became the bottleneck.

Source: [The State of Software Factories](https://www.vincirufus.com/en/posts/state-of-software-factories/).

### Adjustments incorporated into the v0 proposal

- **Flow in code:** the change made by Stripe reinforces this choice.
- **Broader protection:** besides tests, the agent does not change CI configuration or verification scripts without approval.
- **Checks with coverage:** each check reports whether it finished and what it verified.
- **New metric:** failures found after merge.

## Reference cases: what has already been done

These are the most concrete achievements found as of 2027-01-01. Almost all numbers come from the companies or people involved, and the number of PRs does not measure delivered value.

### Large projects

- **[Bun](https://bun.com/blog/bun-in-rust) (2026-07-08):** one engineer moved 535,000 lines of Zig to Rust in 11 days, with up to 64 Claudes and about US$165,000 in tokens. The test suite passed, with no tests skipped or deleted, and 19 known regressions were fixed. Bun belongs to Anthropic.
- **[Anthropic's C compiler](https://www.anthropic.com/engineering/building-c-compiler) (2026-02-05):** 16 agents wrote 100,000 lines in two weeks, for about US$20,000, and the result compiles Linux. It still depends on GCC in parts and generates slow code.

### Continuous operation

- **[Uber](https://www.uber.com/us/en/blog/uber-swe-benchmark/) (2026-12-16):** more than 70% of PRs are attributed to agents. The text does not define the criterion.
- **[T3 Code](https://alexop.dev/posts/how-t3-code-built-a-software-factory/) (2027-01-01):** a bug was fixed and merged 40 minutes after the report. Of the 9,891 PRs merged in December, 1,607 came from the factory, and 867 were waiting for a person on January 1.
- **[Dmitry Rechkin](https://dev.to/dmitryrechkin/1386-pull-requests-in-a-month-how-our-software-factory-works-2306) (2027-01-01):** 1,386 PRs merged in December, with ten projects on two machines. In the last week of the month, about one in every five merges was the factory fixing itself.
- **[Ramp](https://ramp.com/blog/introducing-inspect) (2026-10-27):** the internal agent accounts for 74% of merged PRs.
- **[Shopify](https://shopify.engineering/river-vulnerability-remediation) (2026-09-02):** the queue of vulnerable dependencies fell by about 70% in 11 days. People still decide on risks and approve.
- **[Spotify](https://engineering.atspotify.com/2026/6/code-with-claude-coding-is-no-longer-the-constraint) (2026-06-03):** the latest Java migration took three days. Not all of the 2.5 million automated maintenance PRs are made by AI.

**What to adopt:** start where there is an automatic way to know whether the result is right. Bun had a broad test suite, and the compiler had ready-made tests and GCC to compare against.

**What to avoid:** removing human review too early. T3 Code merged more than 4,000 PRs in one month with agents alone and backtracked because of regressions.

## Additional accounts

These are weaker evidence: an interview, an opinion and a promotional text.

- [Ryan Carson](https://www.oreilly.com/radar/ryan-carson-is-a-one-person-code-factory/) replaced a loop of his own, which was fragile, with Devin, spending US$2,000 to US$3,000 per month.
- [Adrien Cossa](https://dev.to/souliane/coding-is-solved-the-factory-isnt-18i3) combines deterministic checks and evals, but considers behavior evals too noisy to trust.
- [Coroid](https://dev.to/phogberg/what-i-learned-building-an-autonomous-ai-coding-platform-the-hard-way-4c6m) limits the cycles between QA and development to three. The numbers have no independent benchmark.

## Proposal for v0

### Flow

1. Write the spec, with a business side, a technical side and acceptance criteria.
2. Human approval of the spec.
3. Implementation by one agent in an isolated worktree. Without approval, the flow blocks changes to existing tests, CI configuration and verification scripts.
4. Single verification command: lint, types and tests. Each check reports whether it finished and what it verified.
5. Up to two correction attempts. After that, the task goes to a person.
6. Acceptance scenarios the implementer does not see.
7. PR with human review.

Small tasks skip the planning step. Business rules go through the full flow.

### Repository contents

- **run.py:** states, limits, protected files and resuming the flow. Coordination stays in code, with no LLM.
- **adapters:** integration with each agent tool, to switch models without changing the flow.
- **prompts:** plan, implement and fix, in short texts.
- **templates:** spec template.
- **runs:** record of tokens, time, attempts and result of each run.

### Out of v0

Parallel agents, an LLM coordinator, a dashboard, sophisticated memory and automatic merging.

### How to measure

Cost per merged PR, minutes of human attention per merged PR, and failures found after merge.

## Open questions

- Which project will be the pilot?
- What takes the most time today: writing the spec, reviewing the plan or reviewing the PR?
- What kind of error most often slips past the agents?
- Will the factory be for personal use only, or will other people be able to install it?

## Next steps

1. Create the initial backlog in the Nagare project.
2. Choose the pilot project.
3. Write the v0 spec.
4. Run five real tasks and record the results.
