"""Who is calling, and what they may do. Support staff investigate, a lead approves changes."""
import hashlib
import hmac
from dataclasses import dataclass


@dataclass(frozen=True)
class Person:
    name: str
    role: str        # "support" or "lead"


DEMO = {"anna": Person("anna", "support"), "ben": Person("ben", "lead")}


def digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class People:
    """With PEOPLE set, everyone signs in with a key. Without it, two demo people exist and only this computer may connect."""

    def __init__(self, setting: str = ""):
        self.keys: list[tuple[str, Person]] = []
        for entry in filter(None, (e.strip() for e in setting.split(","))):
            parts = entry.split(":")
            if len(parts) != 3 or parts[1] not in ("support", "lead") or len(parts[2]) != 64:
                raise ValueError("PEOPLE entries look like name:support:<sha256 of the key> or name:lead:<sha256 of the key>")
            self.keys.append((parts[2].lower(), Person(parts[0], parts[1])))

    @property
    def demo(self) -> bool:
        return not self.keys

    def find(self, authorization: str, demo_name: str) -> Person | None:
        if self.demo:
            return DEMO.get(demo_name)
        given = digest(authorization.removeprefix("Bearer ").strip())
        found = None
        for stored, person in self.keys:
            if hmac.compare_digest(stored, given):
                found = person
        return found
