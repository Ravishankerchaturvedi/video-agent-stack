import json
import subprocess
import sys
from pathlib import Path

from video_agent_stack.plans import validate_plan

ROOT = Path(__file__).resolve().parent.parent


def test_all_bundled_examples_are_valid():
    for name in ("vertical-clip.json", "voiceover-mux.json", "image-to-video.json"):
        data = json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))
        result = validate_plan(data, source=f"examples/{name}")
        assert result["ok"] is True, result
        assert result["step_count"] == len(data["steps"])
        assert result["tools"] == [step["tool"] for step in data["steps"]]


def test_plan_rejects_unknown_tool():
    result = validate_plan({"name": "bad", "steps": [{"tool": "render_magic", "args": {}}]})
    assert result["ok"] is False
    assert "unknown tool" in result["error"]


def test_plan_rejects_bad_step_arguments():
    result = validate_plan({
        "name": "bad",
        "steps": [{"tool": "smart_clip", "args": {"asset_id": "a", "moments": []}}],
    })
    assert result["ok"] is False
    assert "step 1 (smart_clip)" in result["error"]


def test_plan_rejects_missing_name_and_steps():
    assert validate_plan({"steps": [{"tool": "check_health", "args": {}}]})["ok"] is False
    assert validate_plan({"name": "empty", "steps": []})["ok"] is False
    assert validate_plan([])["ok"] is False


def test_cli_plan_exit_codes():
    ok = subprocess.run(
        [sys.executable, "-m", "video_agent_stack", "plan", "examples/vertical-clip.json", "--json"],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    assert ok.returncode == 0, ok.stderr
    payload = json.loads(ok.stdout)
    assert payload["ok"] is True
    assert payload["name"] == "vertical-clip"

    missing = subprocess.run(
        [sys.executable, "-m", "video_agent_stack", "plan", "examples/missing.json", "--json"],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    assert missing.returncode == 2
    assert json.loads(missing.stdout)["ok"] is False

    invalid = subprocess.run(
        [sys.executable, "-m", "video_agent_stack", "plan", "examples/README.md", "--json"],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    assert invalid.returncode == 2
