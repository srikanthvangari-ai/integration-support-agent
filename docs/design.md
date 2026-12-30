# How it works and why

## The parts

| File | Task |
| --- | --- |
| `app/agent.py` | Asks the model for the next step, runs it through MCP and shows the model the result |
| `app/models.py` | The AI model behind a chat API, and the fixed plan with the same interface |
| `app/mcp_server.py` | Describes the eight tools to any MCP client |
| `app/gate.py` | Checks, limits, masks and records every call. The only way to the systems |
| `app/decisions.py` | What a person may approve, and how an action runs |
| `app/systems.py` | The contract for real systems, and the simulated landscape |
| `app/store.py` | Investigations, steps, proposals and the log |

## Decisions

**The control sits in the gate, not in the prompt.** The prompt also asks the model to be careful, but nothing depends on it. If the prompt were empty, the same calls would be refused.

**The agent uses its own MCP server.** It could call the functions directly. With MCP in between, the agent and an outside client get the same tools and the same limits, and there is only one path to test.

**A proposal needs evidence.** The model has to name the numbered steps that prove its cause. The gate checks that these steps exist, that they worked, and for a change, that the interface itself was checked. This does not prove that the reasoning is right. It makes sure that a person can follow it.

**Actions come from a short list.** The model picks a name such as `restart_consumer`. It cannot write a command, a query or a message.

**The systems have the last word.** `why_not` explains why an action is not possible now, for example a replay while the target is down. It runs when the agent proposes and again right before the action.

**A fixed plan as the baseline.** It makes the project usable without a key. It also answers the question that a customer should ask first: is an AI model better than a checklist?

## When something breaks

| What happens | What the agent does |
| --- | --- |
| The AI service is busy or down | Tries three times, then ends the investigation with a clear message |
| The model writes arguments that are not valid | Tells the model and lets it try again |
| The model keeps calling tools | Stops after 15 calls |
| The model answers without a proposal | Reminds it once, then leaves the ticket to a person |
| A system does not answer | The model sees "did not answer", without internal details |
| Two people approve at the same moment | One of them wins, and the action runs once |
| The facts changed before the approval | The action does not run, and the page says why |
| An action starts but does not confirm | Marked as unclear and never repeated by itself |
| The program stops during an action | The proposal stays on "Being carried out", and a person has to check |

## What a misled model can still do

It can waste its 15 calls, and it can propose the wrong action from the list with a convincing explanation. The approval is the protection against this. The page therefore shows the raw result of each step next to the explanation.

## Personal data

Fields such as email, phone and IBAN are hidden before a result reaches the model or the log. Email addresses and IBANs are also removed from free text. Names in free text are not recognised, and the text of the ticket goes to the model as it was written. Check this before you use real data.

## The log

Each entry carries a hash of the entry before it, so an edit in the middle is visible. Someone with full access to the file could rebuild the whole chain. That is why the Azure setup also sends every event to Log Analytics.
