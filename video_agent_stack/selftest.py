import json
import os
import subprocess
import sys


def check_mcp_server(timeout: float = 15.0) -> dict:
    requests = "\n".join([
        json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "video-agent-stack-self-check", "version": "0.1.0"},
            },
        }),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
    ]) + "\n"

    cmd = [sys.executable, "-m", "video_agent_stack", "mcp"]
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=os.environ.copy(),
        )
    except OSError as exc:
        return {"ok": False, "error": f"could not start server: {exc}"}

    try:
        out, err = proc.communicate(requests, timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        return {"ok": False, "error": f"MCP server did not answer within {timeout:g}s"}

    responses = {}
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and "id" in data:
            responses[data["id"]] = data

    init = responses.get(1)
    listing = responses.get(2)
    if not init or "result" not in init:
        detail = (err or out).strip()[:300]
        return {"ok": False, "error": f"initialize failed: {detail or 'no response'}"}
    if not listing or "result" not in listing:
        return {"ok": False, "error": "tools/list failed"}

    tools = [t.get("name") for t in listing["result"].get("tools", []) if isinstance(t, dict)]
    if not tools:
        return {"ok": False, "error": "tools/list returned no tools"}

    info = init["result"].get("serverInfo", {})
    return {
        "ok": True,
        "server": info,
        "protocol_version": init["result"].get("protocolVersion"),
        "tool_count": len(tools),
        "tools": tools,
        "process_exit": proc.returncode,
    }
