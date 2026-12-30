"""The gate between an AI model and the systems. Every tool call passes here, whoever makes it.

The model is treated as untrusted. It can read, within limits, and it can propose one action. It cannot run one.
"""
import json
import re
import time

from app.knowledge import Runbooks
from app.store import Store
from app.systems import CHANGES, Systems

CAUSES = ("consumer_stopped", "target_down", "fault_fixed", "certificate_expired", "credentials_rejected", "bad_release",
          "bad_data", "blocking_message", "slow_consumer", "rate_limited", "never_sent", "already_done", "unknown")
ACTIONS = (*CHANGES, "hand_over", "no_action")
MAX_CALLS = 15
MAX_TEXT = 4000
PERSONAL = {"email", "phone", "contact", "customer_name", "iban"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")


class Refused(Exception):
    """The call is not allowed or makes no sense. The text is safe to show to the model."""


def mask(value):
    """Remove personal data before anything reaches the model or the log."""
    if isinstance(value, dict):
        return {k: "[hidden]" if k.lower() in PERSONAL else mask(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask(v) for v in value]
    if isinstance(value, str):
        return IBAN.sub("[hidden]", EMAIL.sub("[hidden]", value))
    return value


class Gate:
    """One gate serves one investigation."""

    def __init__(self, run: int, store: Store, systems: Systems, runbooks: Runbooks, may_propose: bool = True):
        self.run, self.store, self.systems, self.runbooks, self.may_propose = run, store, systems, runbooks, may_propose

    def call(self, tool: str, args: dict) -> dict:
        """Run one tool and record it as a numbered step, also when it is refused."""
        began, ok = time.perf_counter(), True
        if len(self.store.steps(self.run)) >= MAX_CALLS:
            raise Refused(f"The limit of {MAX_CALLS} tool calls is reached")
        try:
            result = mask(self._run(tool, args))
        except (Refused, LookupError, ValueError) as e:
            ok, result = False, {"refused": str(e)}
        except Exception:
            ok, result = False, {"refused": "The system did not answer"}   # no internal details for the model
        text = json.dumps(result, ensure_ascii=False)
        if len(text) > MAX_TEXT:
            text, result = text[:MAX_TEXT], {"shortened": text[:MAX_TEXT]}
        number = self.store.add_step(self.run, tool, mask(args), ok, text, round((time.perf_counter() - began) * 1000))
        if not ok:
            raise Refused(f"Step {number}: {result['refused']}")
        return {"step": number, "result": result}

    def _run(self, tool: str, args: dict):
        s = self.systems
        reads = {
            "list_interfaces": lambda: s.interfaces(),
            "trace_message": lambda: s.trace(args["business_key"]) or "No interface has seen this key",
            "check_interface": lambda: s.health(args["interface"]),
            "check_target": lambda: s.target(args["interface"]),
            "read_failed_messages": lambda: s.failed(args["interface"])[:5],
            "recent_changes": lambda: s.changes(args["interface"]),
            "search_runbooks": lambda: self.runbooks.search(args["description"][:500]),
        }
        if tool in reads:
            return reads[tool]()
        if tool == "propose_action":
            return self._propose(**args)
        raise Refused("There is no such tool")

    def _propose(self, interface: str, cause: str, action: str, explanation: str, evidence: list[int], team: str = "") -> dict:
        if not self.may_propose:
            raise Refused("This access is read only")
        if cause not in CAUSES or action not in ACTIONS:
            raise Refused(f"Causes: {', '.join(CAUSES)}. Actions: {', '.join(ACTIONS)}")
        known = {i["interface"]: i for i in self.systems.interfaces()}
        if interface not in known:
            raise Refused(f"No interface is called {interface}")

        checks = []
        steps = {s["number"]: s for s in self.store.steps(self.run) if s["ok"]}
        missing = [n for n in evidence if n not in steps]
        if not evidence or missing:
            raise Refused(f"Name the steps that prove the cause. Not usable: {missing or 'none given'}")
        checks.append(f"Evidence exists: steps {', '.join(map(str, evidence))}")

        about = [steps[n] for n in evidence if interface in steps[n]["result"] or steps[n]["args"].get("interface") == interface]
        if action in CHANGES:
            if not any(s["tool"] in ("check_interface", "check_target") for s in about):
                raise Refused(f"Check {interface} itself before proposing a change to it")
            reason = self.systems.why_not(action, interface)
            if reason:
                raise Refused(f"{action} is not possible now: {reason}")
            checks += [f"The evidence is about {interface}", "The systems allow this action now"]
        teams = {t for i in known.values() for t in (i["sender_team"], i["target_team"])} | {"integration"}
        if action == "hand_over" and team not in teams:
            raise Refused(f"Name the team to hand over to: {', '.join(sorted(teams))}")

        body = {"interface": interface, "cause": cause, "action": action, "explanation": explanation[:1000],
                "evidence": evidence, "team": team if action == "hand_over" else ""}
        number = self.store.propose(self.run, mask(body), checks)
        return {"proposal": number, "status": "Waiting for a person. Nothing has been changed."}
