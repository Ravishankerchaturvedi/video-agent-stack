import json
import sys

from . import __version__
from .backends import BackendClient
from .config import Config
from .tools import TOOL_NAMES, TOOL_SPECS, call_tool

SERVER_NAME = "video-agent-stack"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")


def _error(msg_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


class MCPServer:
    def __init__(self, config: Config | None = None):
        self.config = config or Config.from_env()
        self.client = BackendClient(self.config)

    def handle(self, message):
        if not isinstance(message, dict):
            return _error(None, -32700, "invalid JSON-RPC message")
        msg_id = message.get("id")
        is_notification = "id" not in message
        method = message.get("method")
        params = message.get("params") or {}

        if method == "initialize":
            requested = params.get("protocolVersion") if isinstance(params, dict) else None
            protocol = requested if requested in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
            result = {
                "protocolVersion": protocol,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": __version__},
            }
        elif method == "notifications/initialized":
            return None
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": [
                {
                    "name": spec["name"],
                    "description": spec["description"],
                    "inputSchema": spec["inputSchema"],
                }
                for spec in TOOL_SPECS
            ]}
        elif method == "tools/call":
            if not isinstance(params, dict):
                return _error(msg_id, -32602, "params must be an object")
            name = params.get("name")
            arguments = params.get("arguments") or {}
            if name not in TOOL_NAMES:
                return _error(msg_id, -32602, f"unknown tool: {name}")
            if not isinstance(arguments, dict):
                return _error(msg_id, -32602, "arguments must be an object")
            is_error, payload = call_tool(name, arguments, self.client)
            result = {
                "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                "isError": bool(is_error),
            }
        else:
            if is_notification:
                return None
            return _error(msg_id, -32601, f"method not found: {method}")

        if is_notification:
            return None
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def serve(config: Config | None = None, stdin=None, stdout=None) -> int:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    server = MCPServer(config)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = _error(None, -32700, "parse error")
        else:
            response = server.handle(message)
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0
