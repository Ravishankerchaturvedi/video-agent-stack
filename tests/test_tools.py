import base64

from video_agent_stack.backends import BackendClient
from video_agent_stack.config import Config
from video_agent_stack.tools import TOOL_NAMES, call_tool, validate_tool_arguments


def test_tool_catalog_has_expected_names():
    assert len(TOOL_NAMES) == 15
    assert "check_health" in TOOL_NAMES
    assert "smart_clip" in TOOL_NAMES
    assert "generate_video" in TOOL_NAMES
    assert "stitch_videos" in TOOL_NAMES
    assert len(set(TOOL_NAMES)) == len(TOOL_NAMES)


def test_required_arguments_are_checked():
    assert "model is required" in validate_tool_arguments("generate_image", {"prompt": "x"})
    assert "prompt is required" in validate_tool_arguments("generate_image", {"model": "m"})
    assert "asset_id is required" in validate_tool_arguments("smart_clip", {"moments": [{"start": 0, "end": 1}]})
    assert validate_tool_arguments("generate_image", {"model": "m", "prompt": "x"}) is None


def test_smart_clip_argument_rules():
    base = {"asset_id": "a", "moments": [{"start": 0, "end": 2}]}
    assert validate_tool_arguments("smart_clip", base) is None
    assert "aspect must be one of" in validate_tool_arguments("smart_clip", {**base, "aspect": "4:3"})
    assert "moments" in validate_tool_arguments("smart_clip", {"asset_id": "a", "moments": []})
    assert "end must be greater" in validate_tool_arguments(
        "smart_clip", {"asset_id": "a", "moments": [{"start": 5, "end": 2}]}
    )


def test_mux_and_stitch_argument_rules():
    mux = {"video_asset_id": "v", "audio_asset_id": "a"}
    assert validate_tool_arguments("mux_voiceover", mux) is None
    assert "mode must be one of" in validate_tool_arguments("mux_voiceover", {**mux, "mode": "mix"})
    assert "between 0.0 and 1.0" in validate_tool_arguments("mux_voiceover", {**mux, "duck_volume": 2})
    assert "at least 2" in validate_tool_arguments("stitch_videos", {"asset_ids": ["one"]})


def test_generate_image_forwards_to_media_gen(stub_backend):
    config = Config(media_gen_url=stub_backend["url"], smart_clipper_url=stub_backend["url"])
    client = BackendClient(config)
    is_error, payload = call_tool(
        "generate_image", {"model": "m1", "prompt": "a cup"}, client
    )
    assert is_error is False
    assert payload["asset_id"] == "asset_img_1"
    req = stub_backend["requests"][0]
    assert req["method"] == "POST"
    assert req["path"] == "/api/v1/image/generate"
    assert '"model": "m1"' in req["body"]
    assert req["content_type"] == "application/json"


def test_smart_clip_forwards_to_clipper_and_defaults_aspect(stub_backend):
    config = Config(media_gen_url=stub_backend["url"], smart_clipper_url=stub_backend["url"])
    client = BackendClient(config)
    is_error, payload = call_tool(
        "smart_clip",
        {"asset_id": "asset_1", "moments": [{"start": 0, "end": 3}]},
        client,
    )
    assert is_error is False
    assert payload["clips"][0]["asset_id"] == "asset_clip_1"
    req = stub_backend["requests"][0]
    assert req["path"] == "/api/v1/clip"
    assert '"aspect": "9:16"' in req["body"]


def test_upload_video_decodes_base64_as_multipart(stub_backend):
    config = Config(media_gen_url=stub_backend["url"], smart_clipper_url=stub_backend["url"])
    client = BackendClient(config)
    encoded = base64.b64encode(b"pretend-video-bytes").decode("ascii")
    is_error, payload = call_tool(
        "upload_video", {"file_data": encoded, "filename": "demo.mp4"}, client
    )
    assert is_error is False
    assert payload["ok"] is True
    req = stub_backend["requests"][0]
    assert req["path"] == "/api/v1/clip/upload"
    assert req["content_type"].startswith("multipart/form-data; boundary=")
    assert 'filename="demo.mp4"' in req["body"]
    assert "pretend-video-bytes" in req["body"]


def test_upload_rejects_invalid_base64(stub_backend):
    config = Config(media_gen_url=stub_backend["url"], smart_clipper_url=stub_backend["url"])
    client = BackendClient(config)
    is_error, payload = call_tool(
        "upload_video", {"file_data": "not base64!", "filename": "demo.mp4"}, client
    )
    assert is_error is True
    assert "valid base64" in payload["error"]
    assert stub_backend["requests"] == []


def test_check_health_reports_both_backends(stub_backend):
    config = Config(media_gen_url=stub_backend["url"], smart_clipper_url=stub_backend["url"])
    client = BackendClient(config)
    is_error, payload = call_tool("check_health", {}, client)
    assert is_error is False
    assert payload == {"media_gen": True, "smart_clipper": True}


def test_unreachable_backend_returns_tool_error():
    config = Config(media_gen_url="http://127.0.0.1:1", smart_clipper_url="http://127.0.0.1:1", timeout=1)
    client = BackendClient(config)
    is_error, payload = call_tool("list_image_models", {}, client)
    assert is_error is True
    assert "unreachable" in payload["error"]


def test_get_asset_content_adds_download_url(stub_backend):
    config = Config(media_gen_url=stub_backend["url"], smart_clipper_url=stub_backend["url"])
    client = BackendClient(config)
    is_error, payload = call_tool("get_asset_content", {"asset_id": "asset_demo_9"}, client)
    assert is_error is False
    assert payload["download_url"] == "/api/v1/assets/asset_demo_9/content"
    assert payload["full_url"].endswith("/api/v1/assets/asset_demo_9/content")
