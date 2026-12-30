"""The tools as an MCP server, so that any MCP client can use them through the gate.

Run `python -m app.mcp_server` to connect a desktop assistant or an editor over standard input and output.
"""
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from app.gate import Gate, Refused

Cause = Literal["consumer_stopped", "target_down", "fault_fixed", "certificate_expired", "credentials_rejected", "bad_release",
                "bad_data", "blocking_message", "slow_consumer", "rate_limited", "never_sent", "already_done", "unknown"]
Action = Literal["restart_consumer", "replay_failed", "park_message", "roll_back", "add_consumer", "hand_over", "no_action"]


def build_server(gate: Gate) -> MCPServer:
    server = MCPServer("integration-support", log_level="ERROR")   # refusals are recorded as steps already

    def call(tool: str, **args) -> dict:
        try:
            return gate.call(tool, args)
        except Refused as e:
            raise ToolError(str(e)) from e

    @server.tool(description="List all interfaces with their sender, target and responsible teams.")
    def list_interfaces() -> dict:
        return call("list_interfaces")

    @server.tool(description="Find out where a message is, by its business key, for example SO-1042.")
    def trace_message(business_key: str) -> dict:
        return call("trace_message", business_key=business_key)

    @server.tool(description="Check the consumer and the queue of an interface: status, version, backlog, blocked messages, log.")
    def check_interface(interface: str) -> dict:
        return call("check_interface", interface=interface)

    @server.tool(description="Check the target system of an interface: HTTP status, response time and certificate.")
    def check_target(interface: str) -> dict:
        return call("check_target", interface=interface)

    @server.tool(description="Read up to five failed messages of an interface with their errors. Personal data is hidden.")
    def read_failed_messages(interface: str) -> dict:
        return call("read_failed_messages", interface=interface)

    @server.tool(description="List recent releases and configuration changes of an interface.")
    def recent_changes(interface: str) -> dict:
        return call("recent_changes", interface=interface)

    @server.tool(description="Search the runbooks of the support team by symptom or error text.")
    def search_runbooks(description: str) -> dict:
        return call("search_runbooks", description=description)

    @server.tool(description="Propose one action with its cause and the step numbers that prove it. This ends the investigation. "
                             "A person decides, so nothing changes yet. For hand_over, name the team.")
    def propose_action(interface: str, cause: Cause, action: Action, explanation: str, evidence: list[int], team: str = "") -> dict:
        return call("propose_action", interface=interface, cause=cause, action=action, explanation=explanation,
                    evidence=evidence, team=team)

    return server


if __name__ == "__main__":
    from app.main import build
    service = build()
    run = service.store.start("Opened by an MCP client", "mcp client", "external")
    build_server(service.gate(run)).run()
