"""The systems the agent looks at. `Systems` is the contract. `Simulated` is a made-up landscape for the demo and the tests.

To use the agent on real integrations, write a class with the same methods and pass it to `build` in app/main.py.
"""
from typing import Protocol

from app.store import Store

# What an action needs before it may run. The answer is None when it may, or the reason when it may not.
CHANGES = ("restart_consumer", "replay_failed", "park_message", "roll_back", "add_consumer")


class Systems(Protocol):
    def interfaces(self) -> list[dict]: ...
    def trace(self, key: str) -> list[dict]: ...
    def health(self, interface: str) -> dict: ...
    def target(self, interface: str) -> dict: ...
    def failed(self, interface: str) -> list[dict]: ...
    def changes(self, interface: str) -> list[dict]: ...
    def why_not(self, action: str, interface: str) -> str | None: ...
    def act(self, action: str, interface: str) -> None: ...


FLOWS = {  # name: (what it does, sender, target, team of the sender, team of the target, usual messages per minute)
    "orders-erp": ("Sends paid web shop orders to the ERP", "web shop", "ERP", "shop", "erp", 40),
    "orders-warehouse": ("Sends picking orders from the ERP to the warehouse", "ERP", "warehouse", "erp", "warehouse", 35),
    "invoices-billing": ("Sends invoices from the ERP to the billing portal", "ERP", "billing portal", "erp", "billing", 20),
    "customers-crm": ("Sends new and changed customers to the CRM", "web shop", "CRM", "shop", "crm", 5),
    "shipments-tracking": ("Sends shipment updates from the warehouse to parcel tracking", "warehouse", "parcel tracking", "warehouse", "tracking", 60),
    "payments-bank": ("Sends supplier payments from the ERP to the bank", "ERP", "bank", "erp", "bank", 3),
    "prices-shop": ("Sends price changes from the ERP to the web shop", "ERP", "web shop", "erp", "shop", 15),
    "stock-shop": ("Sends stock levels from the warehouse to the web shop", "warehouse", "web shop", "warehouse", "shop", 80),
}


def healthy(name: str) -> dict:
    purpose, sender, target, sender_team, target_team, rate = FLOWS[name]
    return {
        "about": {"interface": name, "purpose": purpose, "sender": sender, "target": target,
                  "sender_team": sender_team, "target_team": target_team},
        "consumer": {"status": "running", "version": "2.4.0", "previous_version": "2.3.1", "instances": 1,
                     "max_instances": 4, "log": ["Connected to queue", "Batch finished"]},
        "queue": {"waiting": 2, "oldest_minutes": 0, "arriving_per_minute": rate, "processed_per_minute": rate},
        "target": {"http_status": 200, "response_ms": 140, "certificate_days_left": 212, "message": "OK"},
        "failed": [], "stuck": None, "messages": {},
        "changes": [{"minutes_ago": 8 * 24 * 60, "type": "release", "text": "Version 2.4.0 installed"}],
    }


def merge(base: dict, change: dict) -> None:
    for key, value in change.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge(base[key], value)
        else:
            base[key] = value


class Simulated:
    def __init__(self, store: Store):
        self.store = store

    def reset(self, faults: dict[str, dict]) -> None:
        def change(state: dict) -> None:
            state.clear()
            for name in FLOWS:
                state[name] = healthy(name)
                merge(state[name], faults.get(name, {}))
        self.store.change_state("systems", change)

    def _get(self, interface: str) -> dict:
        state = self.store.read_state("systems") or {}
        if interface not in state:
            raise LookupError(f"No interface is called {interface}. Known: {', '.join(state)}")
        return state[interface]

    def interfaces(self) -> list[dict]:
        return [flow["about"] for flow in (self.store.read_state("systems") or {}).values()]

    def trace(self, key: str) -> list[dict]:
        found = []
        for name, flow in (self.store.read_state("systems") or {}).items():
            if key in flow["messages"]:
                found.append({"interface": name, **flow["messages"][key]})
        return found

    def health(self, interface: str) -> dict:
        flow = self._get(interface)
        return {"interface": interface, "consumer": flow["consumer"], "queue": flow["queue"],
                "failed_messages": len(flow["failed"]), "message_blocking_the_queue": flow["stuck"]}

    def target(self, interface: str) -> dict:
        flow = self._get(interface)
        return {"interface": interface, "target": flow["about"]["target"], **flow["target"]}

    def failed(self, interface: str) -> list[dict]:
        return [{k: v for k, v in m.items() if k != "passes_on_replay"} for m in self._get(interface)["failed"]]

    def changes(self, interface: str) -> list[dict]:
        return self._get(interface)["changes"]

    def why_not(self, action: str, interface: str) -> str | None:
        flow = self._get(interface)
        consumer, queue, target = flow["consumer"], flow["queue"], flow["target"]
        if action == "restart_consumer" and consumer["status"] == "running":
            return "The consumer is already running"
        if action == "replay_failed":
            if not flow["failed"]:
                return "There are no failed messages to replay"
            if target["http_status"] != 200 or target["certificate_days_left"] < 0:
                return "The target is not healthy, so a replay would fail again"
        if action == "park_message" and not flow["stuck"]:
            return "No message is blocking the queue"
        if action == "roll_back" and not any(c["type"] == "release" and c["minutes_ago"] <= 7 * 24 * 60 for c in flow["changes"]):
            return "There was no release in the last seven days"
        if action == "add_consumer":
            if consumer["status"] != "running":
                return "The consumer is not running, so a second one hides the real problem"
            if consumer["instances"] >= consumer["max_instances"]:
                return "The largest number of consumers is already running"
            if queue["arriving_per_minute"] <= queue["processed_per_minute"]:
                return "The consumer keeps up with the queue"
        return None

    def act(self, action: str, interface: str) -> None:
        def change(state: dict) -> None:
            flow = state[interface]
            consumer, queue = flow["consumer"], flow["queue"]

            def drain() -> None:
                queue.update(waiting=0, oldest_minutes=0, processed_per_minute=queue["arriving_per_minute"])
                for m in flow["messages"].values():
                    if m["state"] == "waiting":
                        m["state"] = "delivered"

            if action == "restart_consumer":
                consumer["status"] = "running"
                consumer["log"] = ["Started", "Connected to queue"]
                drain()
            elif action == "park_message":
                stuck, flow["stuck"] = flow["stuck"], None
                flow["failed"].append(stuck)
                drain()
                if stuck["key"] in flow["messages"]:
                    flow["messages"][stuck["key"]]["state"] = "failed"
            elif action == "add_consumer":
                consumer["instances"] += 1
                drain()
            elif action == "roll_back":
                consumer.update(version=consumer["previous_version"], log=["Started", "Connected to queue", "Batch finished"])
                flow["changes"].insert(0, {"minutes_ago": 0, "type": "rollback", "text": f"Back to version {consumer['version']}"})
                for m in flow["failed"]:
                    m["passes_on_replay"] = True
            elif action == "replay_failed":
                again = []
                for m in flow["failed"]:
                    if m.get("passes_on_replay"):
                        if m["key"] in flow["messages"]:
                            flow["messages"][m["key"]]["state"] = "delivered"
                    else:
                        again.append({**m, "attempts": m["attempts"] + 1})
                flow["failed"] = again
        self.store.change_state("systems", change)
