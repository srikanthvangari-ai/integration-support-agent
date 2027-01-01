"""Who decides the next step: an AI model behind an OpenAI-style chat API, or a fixed plan that needs no model."""
import asyncio
import json
import re
from dataclasses import dataclass, field

import httpx


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict | None      # None when the model wrote something that is not JSON
    extra: dict = field(default_factory=dict)      # fields that a service adds and wants back, such as Gemini's signature


@dataclass
class Reply:
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    tokens: int = 0


class ModelError(Exception):
    pass


class ChatModel:
    """Works with every service that offers /chat/completions with tools, such as Azure OpenAI, Mistral or Ollama."""

    def __init__(self, url: str, name: str, key: str = "", transport: httpx.AsyncBaseTransport | None = None, wait: float = 2, pause: float = 0):
        self.url, self.name, self.wait, self.pause = url.rstrip("/"), name, wait, pause
        self.client = httpx.AsyncClient(timeout=120, transport=transport, headers={"Authorization": f"Bearer {key}"} if key else {})

    async def reply(self, messages: list[dict], tools: list[dict]) -> Reply:
        body = {"model": self.name, "messages": messages, "tools": tools}
        for attempt in range(3):
            await asyncio.sleep(self.pause)
            try:
                answer = await self.client.post(f"{self.url}/chat/completions", json=body)
            except httpx.HTTPError as e:
                problem = f"The AI service did not answer ({type(e).__name__})"
            else:
                if answer.status_code == 200:
                    return self._read(answer)
                problem = f"The AI service answered with status {answer.status_code}"
                if answer.status_code not in (408, 429) and answer.status_code < 500:
                    break
            if attempt < 2:
                await asyncio.sleep(self.wait * 2 ** attempt)
        raise ModelError(problem)

    @staticmethod
    def _read(answer: httpx.Response) -> Reply:
        try:
            data = answer.json()
            message, calls = data["choices"][0]["message"], []
            for call in message.get("tool_calls") or []:
                try:
                    args = json.loads(call["function"]["arguments"] or "{}")
                except ValueError:
                    args = None
                extra = {k: v for k, v in call.items() if k == "extra_content"}
                calls.append(ToolCall(call["id"], call["function"]["name"], args if isinstance(args, dict) else None, extra))
            return Reply(message.get("content") or "", calls, (data.get("usage") or {}).get("total_tokens", 0))
        except (KeyError, IndexError, TypeError, ValueError) as e:
            raise ModelError("The AI service sent an answer that could not be read") from e


class FixedPlan:
    """The same checks in the same order, then a list of rules. It is the baseline that an AI model has to beat."""
    name = "fixed plan"

    async def reply(self, messages: list[dict], tools: list[dict]) -> Reply:
        ticket = next(m["content"] for m in messages if m["role"] == "user")
        seen = {}
        for m in messages:
            if m["role"] == "tool":
                body = json.loads(m["content"].split("\n", 1)[1]) if "\n" in m["content"] else {}
                seen[m["name"]] = (body.get("step"), body.get("result"))
        used = sum(m["role"] == "tool" for m in messages)

        def ask(name: str, **args) -> Reply:
            return Reply(calls=[ToolCall(f"plan-{used + 1}", name, args)])

        key = re.search(r"\b[A-Z]{2,3}-\d{3,}\b", ticket)
        if "list_interfaces" not in seen:
            return ask("list_interfaces")
        if key and "trace_message" not in seen:
            return ask("trace_message", business_key=key[0])
        found = seen.get("trace_message", (None, None))[1]
        found = found if isinstance(found, list) else []
        interface = self._interface(ticket, seen["list_interfaces"][1], found)
        if not interface or "propose_action" in seen:
            return Reply("I could not find out which interface this is about.")
        for tool in ("check_interface", "check_target", "read_failed_messages", "recent_changes"):
            if tool not in seen:
                return ask(tool, interface=interface["interface"])
        failed = seen["read_failed_messages"][1]
        if failed and "search_runbooks" not in seen:
            return ask("search_runbooks", description=failed[0]["error"])

        cause, action, team, proof, why = self._judge(interface, bool(key), found, seen)
        return ask("propose_action", interface=interface["interface"], cause=cause, action=action, team=team, explanation=why,
                   evidence=[seen[p][0] for p in proof])

    @staticmethod
    def _interface(ticket: str, interfaces: list[dict], found: list[dict]) -> dict | None:
        late = [f for f in found if f["state"] != "delivered"] or found[-1:]
        if late:
            return next(i for i in interfaces if i["interface"] == late[0]["interface"])
        words = {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", ticket.lower())}
        scores = [(len(words & {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", f"{i['purpose']} {i['interface']}".lower())}), i)
                  for i in interfaces]
        best = max(scores, key=lambda s: s[0])
        return best[1] if best[0] >= 2 else None

    @staticmethod
    def _judge(about: dict, has_key: bool, found: list[dict], seen: dict) -> tuple[str, str, str, list[str], str]:
        health, target = seen["check_interface"][1], seen["check_target"][1]
        failed, changes = seen["read_failed_messages"][1], seen["recent_changes"][1]
        status, name = target["http_status"], about["target"]
        if has_key and not found:
            return "never_sent", "hand_over", about["sender_team"], ["trace_message"], \
                f"No interface has seen this number, so the {about['sender']} did not send it."
        if found and all(f["state"] == "delivered" for f in found):
            return "already_done", "no_action", "", ["trace_message"], f"The {name} already received this message."
        if target["certificate_days_left"] < 0:
            return "certificate_expired", "hand_over", about["target_team"], ["check_target"], f"The certificate of the {name} has expired."
        if status in (401, 403):
            return "credentials_rejected", "hand_over", about["target_team"], ["check_target"], f"The {name} rejects the sign-in."
        if status == 429:
            return "rate_limited", "hand_over", about["target_team"], ["check_target"], f"The {name} limits the number of calls."
        if status != 200:
            return "target_down", "hand_over", about["target_team"], ["check_target"], f"The {name} answers with status {status}."
        if health["consumer"]["status"] != "running":
            return "consumer_stopped", "restart_consumer", "", ["check_interface", "check_target"], \
                f"The consumer is {health['consumer']['status']}, and the {name} is healthy."
        if health["message_blocking_the_queue"]:
            return "blocking_message", "park_message", "", ["check_interface"], \
                f"Message {health['message_blocking_the_queue']['key']} is tried again and again and blocks the others."
        release = next((c for c in changes if c["type"] == "release" and c["minutes_ago"] <= 7 * 24 * 60), None)
        if release and len(failed) >= 3 and all(m["minutes_ago"] <= release["minutes_ago"] for m in failed):
            return "bad_release", "roll_back", "", ["check_interface", "read_failed_messages", "recent_changes"], \
                f"All failures started after this release: {release['text']}."
        if failed:
            book = seen["search_runbooks"][1][0]
            if book["cause"] == "bad_data":
                return "bad_data", "hand_over", about["sender_team"], ["read_failed_messages", "search_runbooks"], \
                    f"The {name} refuses a value: {failed[0]['error']}"
            if book["cause"] in ("fault_fixed", "target_down"):
                return "fault_fixed", "replay_failed", "", ["check_target", "read_failed_messages"], \
                    f"The {name} is healthy again, but failed messages were not sent again."
        queue = health["queue"]
        if queue["arriving_per_minute"] > queue["processed_per_minute"]:
            return "slow_consumer", "add_consumer", "", ["check_interface"], \
                f"{queue['arriving_per_minute']} messages arrive per minute, but only {queue['processed_per_minute']} are processed."
        return "unknown", "hand_over", "integration", ["check_interface", "check_target"], "The usual checks do not explain this."
