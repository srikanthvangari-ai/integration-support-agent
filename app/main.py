"""Start the agent: `demo` with made-up problems, `serve` for normal use, `key` to make a sign-in key."""
import logging
import secrets
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from app import settings
from app.gate import Gate
from app.knowledge import Runbooks
from app.models import ChatModel, FixedPlan
from app.people import People, digest
from app.scenarios import demo
from app.store import Store
from app.systems import Simulated, Systems

LOCAL = ("127.0.0.1", "localhost")


@dataclass
class Service:
    store: Store
    systems: Systems
    runbooks: Runbooks
    model: ChatModel | FixedPlan
    people: People
    examples: list[str] = field(default_factory=list)

    def gate(self, run: int) -> Gate:
        return Gate(run, self.store, self.systems, self.runbooks, may_propose=settings.get("READ_ONLY") != "1")


def pick_model() -> ChatModel | FixedPlan:
    url, name = settings.get("LLM_URL"), settings.get("LLM_MODEL")
    if bool(url) != bool(name):
        raise SystemExit("Set both LLM_URL and LLM_MODEL, or neither")
    return ChatModel(url, name, settings.get("LLM_KEY"), pause=float(settings.get("LLM_PAUSE", "0"))) if url else FixedPlan()


def build(database: Path | None = None, systems: Systems | None = None) -> Service:
    settings.load_env()
    store = Store(database or settings.get("DATABASE", str(settings.ROOT / "var" / "agent.db")))
    examples: list[str] = []
    if systems is None:
        systems = Simulated(store)
        faults, examples = demo()
        if not systems.interfaces():
            systems.reset(faults)
    books = Runbooks(settings.ROOT / "runbooks", settings.get("EMBEDDER", "local"))
    return Service(store, systems, books, pick_model(), People(settings.get("PEOPLE")), examples)


def serve(service: Service) -> None:
    import uvicorn

    from app.web import build_web
    host, port = settings.get("WEB_HOST", "127.0.0.1"), int(settings.get("WEB_PORT", "8100"))
    if host not in LOCAL and service.people.demo:
        raise SystemExit("Set PEOPLE before other computers can connect. Create keys with: python -m app.main key")
    hosts = [h.strip() for h in settings.get("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")]
    if settings.get("LOG_EVENTS") == "1":     # one JSON line per event, ready for a log service
        events = logging.getLogger("events")
        events.setLevel(logging.INFO)
        events.addHandler(logging.StreamHandler(sys.stdout))
    print(f"Open http://{'127.0.0.1' if host in LOCAL else host}:{port}   (AI model: {service.model.name})", flush=True)
    uvicorn.run(build_web(service, hosts), host=host, port=port, log_level="warning")


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if command == "demo":
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            serve(build(Path(folder) / "demo.db"))
    elif command == "serve":
        serve(build())
    elif command == "key":
        key = secrets.token_urlsafe(24)
        print(f"Key for the person (shown once): {key}\nEntry for PEOPLE: name:support:{digest(key)}")
    else:
        raise SystemExit("Use demo, serve or key")


if __name__ == "__main__":
    main()
