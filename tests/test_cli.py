import json
import subprocess
import sys

from video_agent_stack.cli import build_parser


def test_tools_command_json():
    proc = subprocess.run(
        [sys.executable, "-m", "video_agent_stack", "tools", "--json"],
        capture_output=True, text=True, timeout=20,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["count"] == 15
    assert {t["name"] for t in payload["tools"]}.__contains__("check_job")


def test_parser_exposes_three_commands():
    parser = build_parser()
    for cmd in ("mcp", "plan", "tools"):
        args = parser.parse_args([cmd] + (["x"] if cmd == "plan" else []))
        assert args.command == cmd
