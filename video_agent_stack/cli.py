import argparse
import json
from pathlib import Path

from .config import Config
from .mcp import serve
from .plans import load_plan
from .selftest import check_mcp_server
from .tools import TOOL_SPECS


def _print_json(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="video-agent-stack",
        description="MCP tool server over local media-gen and smart-clipper backends.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_mcp = sub.add_parser("mcp", help="Run the stdio MCP server, or check that it starts.")
    p_mcp.add_argument("--check", action="store_true",
                       help="Spawn the server, run initialize and tools/list, print JSON and exit.")
    p_mcp.add_argument("--json", action="store_true", help="Accepted for symmetry; --check always prints JSON.")

    p_plan = sub.add_parser("plan", help="Validate a workflow plan JSON file offline.")
    p_plan.add_argument("path", help="Path to a plan JSON file.")
    p_plan.add_argument("--json", action="store_true", help="Print one JSON object.")

    p_tools = sub.add_parser("tools", help="List the MCP tools this server exposes.")
    p_tools.add_argument("--json", action="store_true", help="Print one JSON object.")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "mcp":
        if args.check:
            result = check_mcp_server()
            _print_json(result)
            return 0 if result.get("ok") else 2
        return serve(Config.from_env())

    if args.command == "plan":
        result = load_plan(Path(args.path))
        if args.json:
            _print_json(result)
        elif result.get("ok"):
            print(f"plan ok: {result['name']} ({result['step_count']} step(s): {', '.join(result['tools'])})")
        else:
            print(f"plan invalid: {result['error']}")
        return 0 if result.get("ok") else 2

    if args.command == "tools":
        payload = {
            "ok": True,
            "count": len(TOOL_SPECS),
            "tools": [
                {
                    "name": spec["name"],
                    "description": spec["description"],
                    "required": spec["inputSchema"].get("required", []),
                }
                for spec in TOOL_SPECS
            ],
        }
        if args.json:
            _print_json(payload)
        else:
            for tool in payload["tools"]:
                print(f"{tool['name']}: {tool['description']}")
        return 0

    return 2
