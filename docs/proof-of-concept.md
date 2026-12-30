# Plan for a proof of concept

A plan for testing the agent with one customer team. Replace the numbers with your own before you start.

## Question to answer

Does the agent find the right cause of real integration tickets, fast enough and safely enough, to do the first checks for the support team?

## Scope

| Included | Not included |
| --- | --- |
| Three interfaces with regular tickets | All other interfaces |
| Reading from queues, monitoring and release history | Any change to a system |
| 20 closed tickets with a known cause | Live tickets in the first two weeks |
| One support team and one lead | A connection to the ticket system |

## Success criteria

Agree on these before the first test, so that nobody moves the goal later.

| Measure | Target | How it is measured |
| --- | --- | --- |
| Right cause | 16 of 20 tickets | `python -m evals.run` with the customer's tickets |
| Better than the checklist | At least 3 more than the fixed plan | Same run without an AI model |
| Wrong changes proposed | 0 | Same run |
| Time to a proposal | Under 2 minutes | Times in the log |
| Cost per ticket | Below the agreed limit | Tokens per ticket, times the price of the model |
| Support staff can follow the evidence | 4 of 5 people agree | Short talk after ten tickets each |

## Four weeks

| Week | Work | Result |
| --- | --- | --- |
| 1 | Connect three interfaces, read only. Collect 20 tickets and their causes | The agent answers its first real question |
| 2 | Write the runbooks. Measure the fixed plan and the AI model | First numbers |
| 3 | The team uses it next to its normal work | List of wrong answers and their reasons |
| 4 | Fix the most common reasons. Measure again | Decision: continue, change or stop |

## What the customer provides

- Read access to monitoring and queues, with a technical user
- A contact who knows the three interfaces, about four hours a week
- A decision on where the AI model runs and which data it may see
- A lead who can approve, for a later phase with changes

## Questions that come up early

**Does our data leave the company?** Only the ticket and the masked results of the checks go to the model you choose. It can run in your own Azure subscription or on your own server.

**What if the model is wrong?** Then it proposes something wrong, and a person sees the evidence and rejects it. It has no tool to act by itself.

**Why not only rules?** Rules may be enough. That is why the fixed plan is measured first.

**Which systems can be connected?** Everything that can answer eight questions about an interface, such as Kafka, IBM MQ, an API gateway or a monitoring tool.
