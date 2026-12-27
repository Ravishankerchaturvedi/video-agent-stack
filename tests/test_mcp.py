import json
import os
import subprocess
import sys

from video_agent_stack.selftest import check_mcp_server


def _run_mcp(messages, env=None):
    payload = "\n".join(json.dumps(m) for m in messages) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "video_agent_stack", "mcp"],
        input=payload,
        capture_output=True,
        text=True,
        timeout=20,
        env=env or os.environ.copy(),
    )
    assert proc.returncode == 0, proc.stderr
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


def test_mcp_initialize_and_tools_list():
    responses = _run_mcp([
        {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "test", "version": "1"}},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "ping", "params": {}},
    ])
    by_id = {r["id"]: r for r in responses if "id" in r}
    assert set(by_id) == {1, 2, 3}
    init = by_id[1]["result"]
    assert init["serverInfo"]["name"] == "video-agent-stack"
    assert init["protocolVersion"] == "2025-06-18"
    assert init["capabilities"]["tools"]["listChanged"] is False
    tools = by_id[2]["result"]["tools"]
    assert len(tools) == 15
    names = {t["name"] for t in tools}
    assert {"generate_image", "generate_video", "smart_clip", "mux_voiceover", "stitch_videos"} <= names
    assert by_id[3]["result"] == {}


def test_mcp_handles_errors_and_notifications():
    responses = _run_mcp([
        {"jsonrpc": "2.0", "id": 1, "method": "does/not/exist", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "no_such_tool", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "generate_image", "arguments": {"model": "m"}}},
    ])
    by_id = {r["id"]: r for r in responses if "id" in r}
    assert by_id[1]["error"]["code"] == -32601
    assert by_id[2]["error"]["code"] == -32602
    bad_args = by_id[3]["result"]
    assert bad_args["isError"] is True
    assert "prompt is required" in json.loads(bad_args["content"][0]["text"])["error"]


def test_mcp_calls_stub_backends(stub_backend):
    env = os.environ.copy()
    env["MEDIA_GEN_URL"] = stub_backend["url"]
    env["SMART_CLIPPER_URL"] = stub_backend["url"]
    responses = _run_mcp([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "generate_image", "arguments": {"model": "m1", "prompt": "cup"}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "smart_clip", "arguments": {
             "asset_id": "asset_1", "moments": [{"start": 0, "end": 2}], "aspect": "1:1"}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
         "params": {"name": "check_health", "arguments": {}}},
    ], env=env)
    by_id = {r["id"]: r for r in responses if "id" in r}
    image = json.loads(by_id[2]["result"]["content"][0]["text"])
    clips = json.loads(by_id[3]["result"]["content"][0]["text"])
    health = json.loads(by_id[4]["result"]["content"][0]["text"])
    assert image["asset_id"] == "asset_img_1"
    assert clips["clips"][0]["asset_id"] == "asset_clip_1"
    assert health == {"media_gen": True, "smart_clipper": True}
    paths = [r["path"] for r in stub_backend["requests"]]
    assert "/api/v1/image/generate" in paths
    assert "/api/v1/clip" in paths
    assert "/health" in paths


def test_self_check_proves_server_starts():
    result = check_mcp_server()
    assert result["ok"] is True, result
    assert result["server"]["name"] == "video-agent-stack"
    assert result["tool_count"] == 15
    assert "smart_clip" in result["tools"]
    assert result["process_exit"] == 0


def test_cli_mcp_check_exit_code():
    proc = subprocess.run(
        [sys.executable, "-m", "video_agent_stack", "mcp", "--check"],
        capture_output=True, text=True, timeout=25,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["tool_count"] == 15
