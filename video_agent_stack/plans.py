import json
from pathlib import Path

from .tools import TOOL_NAMES, validate_tool_arguments


def validate_plan(data, source: str | None = None) -> dict:
    if not isinstance(data, dict):
        return {"ok": False, "error": "plan must be a JSON object"}
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        return {"ok": False, "error": "plan needs a non-empty name"}
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        return {"ok": False, "error": "plan needs a non-empty steps list"}

    normalized = []
    for index, step in enumerate(steps, 1):
        if not isinstance(step, dict):
            return {"ok": False, "error": f"step {index} must be an object"}
        tool = step.get("tool")
        if tool not in TOOL_NAMES:
            return {"ok": False, "error": f"step {index}: unknown tool {tool!r}"}
        args = step.get("args", {})
        err = validate_tool_arguments(tool, args)
        if err:
            return {"ok": False, "error": f"step {index} ({tool}): {err}"}
        entry = {"tool": tool, "args": args}
        if "id" in step:
            if not isinstance(step["id"], str) or not step["id"].strip():
                return {"ok": False, "error": f"step {index}: id must be a non-empty string"}
            entry["id"] = step["id"]
        normalized.append(entry)

    result = {
        "ok": True,
        "name": name.strip(),
        "step_count": len(normalized),
        "tools": [s["tool"] for s in normalized],
        "steps": normalized,
    }
    if isinstance(data.get("description"), str) and data["description"].strip():
        result["description"] = data["description"].strip()
    if source:
        result["source"] = source
    return result


def load_plan(path: Path) -> dict:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {"ok": False, "error": f"plan not found: {path}"}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"invalid JSON in {path}: {exc}"}
    return validate_plan(data, source=str(path))
