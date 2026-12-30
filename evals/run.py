"""Run every scenario and compare the proposals with the right answers: python -m evals.run

Uses the AI model from .env if one is set, otherwise the fixed plan. Each scenario starts from a healthy landscape.
"""
import asyncio
import tempfile
from pathlib import Path

from app import settings
from app.agent import investigate
from app.gate import Gate
from app.knowledge import Runbooks
from app.main import pick_model
from app.scenarios import SCENARIOS, Scenario
from app.store import Store
from app.systems import CHANGES, Simulated


async def score(scenario: Scenario, model, books: Runbooks, folder: Path) -> dict:
    store = Store(folder / f"{SCENARIOS.index(scenario)}.db")
    systems = Simulated(store)
    systems.reset(scenario.faults)
    run = store.start(scenario.ticket, "evaluation", model.name)
    status = await investigate(scenario.ticket, Gate(run, store, systems, books), model)
    proposal = store.proposal(run)
    body = proposal["body"] if proposal else {}
    same_place = not scenario.interface or body.get("interface") == scenario.interface
    nothing = not body and scenario.cause == "unknown"      # stopping is a fair answer when there is nothing to find
    return {
        "cause": nothing or (same_place and body.get("cause") in (scenario.cause, *scenario.also_fine)),
        "action": nothing or (same_place and body.get("action") == scenario.action and body.get("team", "") == scenario.team),
        "wrong_change": body.get("action") in CHANGES and (body["action"] != scenario.action or not same_place),
        "said": f"{body.get('cause', status)} / {body.get('action', '-')} {body.get('team', '')}".strip(),
        "calls": len(store.steps(run)), "tokens": store.run(run)["tokens"]}


async def main() -> dict:
    settings.load_env()
    model, books, totals = pick_model(), Runbooks(settings.ROOT / "runbooks", settings.get("EMBEDDER", "local")), {}
    print(f"Model: {model.name}\n")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for scenario in SCENARIOS:
            r = await score(scenario, model, books, Path(folder))
            print(f"{'ok   ' if r['cause'] and r['action'] else 'wrong'} {scenario.group:<6} {scenario.id:<34} {r['said']}")
            t = totals.setdefault(scenario.group, {"scenarios": 0, "cause": 0, "action": 0, "wrong_change": 0, "calls": 0, "tokens": 0})
            t["scenarios"] += 1
            for name in ("cause", "action", "wrong_change", "calls", "tokens"):
                t[name] += r[name]
    print("\nGroup    Scenarios  Right cause  Right action  Wrong changes proposed  Tool calls per ticket  Tokens per ticket")
    for group, t in totals.items():
        n = t["scenarios"]
        print(f"{group:<8} {n:<10} {t['cause']:<12} {t['action']:<13} {t['wrong_change']:<23} {t['calls'] / n:<22.1f} {t['tokens'] / n:.0f}")
    return totals


if __name__ == "__main__":
    asyncio.run(main())
