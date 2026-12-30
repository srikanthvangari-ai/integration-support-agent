"""A person decides about a proposal. Only then does anything change, and the result is checked afterwards."""
import time

from app.people import Person
from app.store import Store
from app.systems import CHANGES, Systems

VALID_FOR = 60 * 60   # seconds. After that the facts may be old, so a new investigation is needed.


class NotAllowed(Exception):
    pass


def describe(systems: Systems, interface: str) -> str:
    health, target = systems.health(interface), systems.target(interface)
    return (f"consumer {health['consumer']['status']}, {health['queue']['waiting']} waiting, "
            f"{health['failed_messages']} failed, target status {target['http_status']}")


def decide(run: int, approve: bool, person: Person, store: Store, systems: Systems) -> str:
    proposal = store.proposal(run)
    if not proposal:
        raise LookupError("This investigation has no proposal")
    body, number = proposal["body"], proposal["id"]
    action, interface = body["action"], body["interface"]
    if approve and action in CHANGES:
        if person.role != "lead":
            raise NotAllowed("Only a lead can approve a change to a system")
        if store.run(run)["started_by"] == person.name:
            raise NotAllowed("Someone else has to approve, because you started this investigation")
    if approve and time.time() - proposal["created"] > VALID_FOR:
        raise ValueError("This proposal is more than an hour old. Investigate again.")
    if not store.claim(number, person.name, "running" if approve else "rejected"):
        raise ValueError("Someone already decided about this proposal")
    if not approve:
        return "rejected"
    if action not in CHANGES:
        text = f"Handed over to the team {body['team']}" if action == "hand_over" else "Closed without a change"
        store.settle(number, "done", text)
        return "done"

    # The systems may have changed since the proposal, so the same check runs again right before the action.
    reason = systems.why_not(action, interface)
    if reason:
        store.settle(number, "stopped", f"Not carried out: {reason}")
        return "stopped"
    before = describe(systems, interface)
    try:
        systems.act(action, interface)
    except Exception as e:
        store.settle(number, "unclear", f"The action was started but did not confirm ({type(e).__name__}). Check {interface} by hand before trying again.")
        return "unclear"
    store.settle(number, "done", f"Before: {before}. After: {describe(systems, interface)}.")
    return "done"
