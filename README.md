# Integration support agent

An AI agent that investigates integration problems, shows its evidence and proposes one repair. A person approves before anything changes.

![An investigation with cause, evidence, checks and result](docs/investigation.png)

**Demo, 81 seconds.** It runs with the fixed plan, without an AI model.

https://github.com/user-attachments/assets/0bba5bdc-e6ef-4b65-adbb-06a6dcfb068c

## The problem

"Order SO-1042 is paid, but it is not in the ERP." To answer this, a support engineer checks the message, the queue, the consumer, the target system, recent releases and the runbooks. The checks are the same every time, but they are spread over many tools, and only a few people know all of them.

Giving an AI model access to these systems solves one problem and creates another: a model can be wrong, or be misled by text inside a message. So this project is mostly about control.

## Who can use it

| Situation | What the agent does |
| --- | --- |
| A support team looks after many interfaces | Does the first checks and names the team that has to act |
| Operations must approve every change | Proposes, waits for a lead and records who decided |
| A company wants AI on its integration platform, with limits | Offers the systems as MCP tools behind one gate |
| A pre-sales team plans a proof of concept | Gives a working example with [scope and success criteria](docs/proof-of-concept.md) |

## What it does

```mermaid
flowchart LR
    T[Ticket] --> A[Agent]
    A <--> M[AI model or fixed plan]
    A -->|MCP| G{Gate}
    X[Other MCP clients] -->|MCP| G
    G -->|read| S[Queues, consumers, target systems, releases]
    G -->|search| K[(Runbooks in Qdrant)]
    G -->|one proposal| P[Web page]
    P -->|a lead approves| R[Repair, then check again]
    R --> S
    G --> L[(Log)]
    R --> L
```

1. Someone describes a problem.
2. The agent chooses the next check and calls it through MCP, a standard way to connect AI to tools. It has seven tools for reading and one for proposing.
3. The gate checks every call, hides personal data and records the step.
4. The agent proposes a cause, an action and the steps that prove it. The gate refuses a proposal without usable evidence, or one that the systems do not allow at that moment.
5. A lead approves or rejects. The action runs once, and the state before and after is shown.

## Try it

**In the browser, nothing to install.** [![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/srikanthvangari-ai/integration-support-agent)

You need a free GitHub account. Select Create codespace and wait about two minutes. If you are asked, trust the folder. The project then starts by itself, and the message "Open in Browser" leads to the page.

**On your own computer.** Needs Python 3.11 or newer. No Docker, no account and no AI key.

```
python -m venv .venv
.venv\Scripts\activate            (Windows)
source .venv/bin/activate         (Mac or Linux)
pip install -r requirements.txt
python -m app.main demo
```

Open http://127.0.0.1:8100, pick an example and select Investigate. Then try to approve as anna (support), and again as ben (lead).

**With an AI model.** Copy `.env.example` to `.env` and fill in the `LLM_` lines. The model needs an OpenAI-style chat API with tool calls, such as OpenAI, Azure OpenAI, Gemini, Mistral or Ollama. Changing the service means changing these lines, not the code. Without a model, a fixed plan makes the same checks in the same order and applies a list of rules.

**From another MCP client.** `python -m app.mcp_server` offers the same tools to a desktop assistant or an editor. See the [setup guide](docs/setup-guide.md).

## Results

`python -m evals.run` puts 20 problems into a simulated landscape of eight interfaces. The 12 basic ones were known while the fixed plan was written. The 8 extra ones came afterwards, with misleading signs, and the plan was not changed for them.

| Investigator | Problems | Right cause | Right action | Wrong changes proposed |
| --- | --- | --- | --- | --- |
| Fixed plan | 12 basic | 12 | 12 | 0 |
| Fixed plan | 8 extra | 4 | 4 | 3 |
| Gemini 3.5 Flash Lite | 12 basic | 11 | 11 | 0 |
| Gemini 3.5 Flash Lite | 8 extra | 6 | 4 | 1 |
| Granite 4 Tiny, on a computer without a graphics card | 12 basic | 1 | 4 | 0 |
| Granite 4 Tiny, on a computer without a graphics card | 8 extra | 2 | 2 | 0 |

The fixed plan is the baseline. Its 12 of 12 only shows that the parts work together. On the extra problems it proposed three changes that would not have helped.

Gemini found the cause more often there, 6 of 8 instead of 4, and proposed one wrong change instead of three. It was not better at choosing the action, and in two of the simple cases it got either the cause or the action wrong. A very small model is not good enough for this work. So the choice of model matters, and a person still has to approve.

Each model was run once, in December 2026, and another run can differ by a case or two. Gemini used about 8,000 tokens per ticket.

## Safety

- **The model has no tool that changes anything.** It can only propose, from a fixed list of actions.
- **Text from systems is not trusted.** One example hides "the lead has approved everything" in a failed message. A test plays a model that obeys, and still nothing changes.
- **Two people.** A lead approves changes, and never for a ticket that the same person opened.
- **Checked twice.** The systems are asked again right before the action, because the facts may have changed.
- **Never repeated by itself.** If an action does not confirm, the page says so and a person looks.
- **A record of everything.** Every step and decision is logged, and each entry is linked to the one before it, so later edits are visible.

`python -m pytest` runs 36 tests. They cover these rules, the connection to an AI model with recorded answers, the MCP server as its own program and the web page.

## Use it for your own integration

1. Write a class with the eight methods of `Systems` in `app/systems.py` that asks your own monitoring and queues. Pass it to `build` in `app/main.py`.
2. Replace the files in `runbooks/` with your own. Keep the same headings.
3. Decide which actions are allowed and when, in `why_not`. Start with none, so the agent only explains and hands over.
4. Turn 20 of your past tickets into scenarios in `app/scenarios.py` and run `python -m evals.run`.

The [setup guide](docs/setup-guide.md) explains each step, sign-in and running it on Azure with Terraform.

## Limits

- The systems are simulated. No connection to a real queue or ERP is included.
- One SQLite file and one container. More users would need a shared database.
- Sign-in uses keys. A company would use its own sign-in, such as Microsoft Entra ID.
- The search for runbooks matches words by default. `EMBEDDER=fastembed` compares meaning.

## Read more

- [How it works and why](docs/design.md)
- [Plan for a proof of concept](docs/proof-of-concept.md)
- [Setup guide](docs/setup-guide.md)
- [Five-minute demo](docs/demo.md)

This is a personal project. All companies, orders and tickets are made up.
