# Evidence checklist: <project id>

Put these files under `evidence/`. Name them as shown so the grader can find them.

## Setup and cost
- [ ] `budget.png` or `budget-arn.txt`: AWS Budgets USD 10 with the 4 alerts
- [ ] `cost-estimate.md` (copy of `docs/cost-estimate.md`)

## Deployment (25 points)
- [ ] `deploy-log.txt`: output of the documented deploy commands from a clean checkout
- [ ] `smoke-test.txt`: transcript of every MUST scenario against the live runtime (request id, output, latency)
- [ ] `services.txt`: AgentCore services used (CLI status or console view) and what each does in the project
- [ ] `trace-success.png` (or JSON) and `trace-rejected-or-limited.png`
- [ ] `teardown-log.txt`: output of `scripts/teardown`
- [ ] `tag-search.txt`: Resource Groups Tagging search for `course-project=<id>` shows nothing left
- [ ] `cost-next-day.png` (SHOULD): Cost Explorer filtered by the tag, flat after teardown

## Offline quality
- [ ] `pytest-output.txt`: offline suite green (no AWS credentials set in that shell)
- [ ] `caps-proof.txt`: one line per cap with the test name that proves it

## Process
- [ ] `docs/decisions.md` (at least 5 entries), `docs/ai-notes.md` (at least 3 entries), `tasks.md` with time log
