"""The web page and its API."""
import asyncio
import json
import logging

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.agent import investigate
from app.decisions import NotAllowed, decide
from app.people import DEMO, Person
from app.settings import ROOT

MAX_RUNNING = 3


class Ticket(BaseModel):
    text: str = Field(min_length=10, max_length=2000)


class Answer(BaseModel):
    approve: bool


def build_web(service, hosts: list[str]) -> FastAPI:
    app = FastAPI(title="Integration support agent", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    store, running = service.store, set()

    def who(authorization: str, person: str) -> Person:
        # Another website cannot add these headers without permission, so it cannot act in your name.
        found = service.people.find(authorization, person)
        if not found:
            raise HTTPException(401, "Sign in first")
        return found

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(ROOT / "app" / "page.html", headers={"Content-Security-Policy": "frame-ancestors 'none'"})

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/setup")
    def setup() -> dict:
        return {"demo": service.people.demo, "people": [vars(p) for p in DEMO.values()] if service.people.demo else [],
                "examples": service.examples if service.people.demo else []}

    @app.get("/api/state")
    def state(authorization: str = Header(""), x_person: str = Header("")) -> dict:
        me = who(authorization, x_person)
        return {"me": vars(me), "model": service.model.name, "log_intact": store.log_is_intact(), "runs": store.runs()}

    @app.get("/api/runs/{run}")
    def details(run: int, authorization: str = Header(""), x_person: str = Header("")) -> dict:
        who(authorization, x_person)
        try:
            found = store.run(run)
        except LookupError as e:
            raise HTTPException(404, str(e))
        steps = [{**s, "result": _pretty(s["result"])} for s in store.steps(run)]
        return {**found, "steps": steps, "proposal": store.proposal(run)}

    @app.post("/api/runs")
    async def start(ticket: Ticket, authorization: str = Header(""), x_person: str = Header("")) -> dict:
        me = who(authorization, x_person)
        if len(running) >= MAX_RUNNING:
            raise HTTPException(429, "Three investigations are already running. Try again in a moment.")
        run = store.start(ticket.text, me.name, service.model.name)
        task = asyncio.create_task(investigate(ticket.text, service.gate(run), service.model))
        running.add(task)
        task.add_done_callback(_finished)
        return {"run": run}

    def _finished(task: asyncio.Task) -> None:
        running.discard(task)
        if not task.cancelled() and task.exception():
            logging.error("An investigation failed", exc_info=task.exception())

    @app.post("/api/runs/{run}/decision")
    def decision(run: int, answer: Answer, authorization: str = Header(""), x_person: str = Header("")) -> dict:
        me = who(authorization, x_person)
        try:
            return {"status": decide(run, answer.approve, me, store, service.systems)}
        except LookupError as e:
            raise HTTPException(404, str(e))
        except NotAllowed as e:
            raise HTTPException(403, str(e))
        except ValueError as e:
            raise HTTPException(409, str(e))

    return app


def _pretty(text: str) -> str:
    try:
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        return text
