import base64
import binascii
from urllib.parse import quote, urlencode

from .backends import BackendClient

MEDIA_GEN = ["media_gen"]
CLIPPER = ["smart_clipper"]
EITHER = ["media_gen", "smart_clipper"]

ASPECTS = ("9:16", "16:9", "1:1")
MUX_MODES = ("replace", "duck")
ASSET_TYPES = ("video", "image", "audio", "document")


def _schema(properties: dict, required: list | None = None) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
    }


TOOL_SPECS = [
    {
        "name": "check_health",
        "description": "Report whether the media-gen and smart-clipper backends answer their health endpoints.",
        "inputSchema": _schema({}),
        "required": [],
    },
    {
        "name": "generate_image",
        "description": "Generate or edit an image from a text prompt through media-gen and return its asset record.",
        "inputSchema": _schema({
            "model": {"type": "string", "description": "Model ID from list_image_models."},
            "prompt": {"type": "string", "description": "Text description of the image."},
            "image_url": {"type": "string", "description": "Optional source image URL for image-to-image."},
        }, ["model", "prompt"]),
        "required": ["model", "prompt"],
    },
    {
        "name": "list_image_models",
        "description": "List the image generation models the media-gen backend offers.",
        "inputSchema": _schema({}),
        "required": [],
    },
    {
        "name": "generate_video",
        "description": "Submit an asynchronous video generation job and return its job ID.",
        "inputSchema": _schema({
            "model": {"type": "string", "description": "Model ID from list_video_models."},
            "prompt": {"type": "string", "description": "Text description of the video."},
            "image_url": {"type": "string", "description": "Optional source image URL for image-to-video."},
            "resolution": {"type": "string", "description": "Optional resolution label."},
            "aspect_ratio": {"type": "string", "description": "Optional aspect ratio such as 9:16."},
            "duration": {"type": "number", "description": "Optional duration in seconds."},
        }, ["model", "prompt"]),
        "required": ["model", "prompt"],
    },
    {
        "name": "list_video_models",
        "description": "List the video generation models the media-gen backend offers.",
        "inputSchema": _schema({}),
        "required": [],
    },
    {
        "name": "check_job",
        "description": "Check the status of a media-gen generation job by job ID.",
        "inputSchema": _schema({
            "job_id": {"type": "string", "description": "Job ID returned by generate_video."},
        }, ["job_id"]),
        "required": ["job_id"],
    },
    {
        "name": "upload_video",
        "description": "Upload a base64-encoded video file to the backend asset store and return its asset ID.",
        "inputSchema": _schema({
            "file_data": {"type": "string", "description": "Base64-encoded video bytes."},
            "filename": {"type": "string", "description": "Filename including extension."},
        }, ["file_data", "filename"]),
        "required": ["file_data", "filename"],
    },
    {
        "name": "upload_audio",
        "description": "Upload a base64-encoded audio file to the backend asset store and return its asset ID.",
        "inputSchema": _schema({
            "file_data": {"type": "string", "description": "Base64-encoded audio bytes."},
            "filename": {"type": "string", "description": "Filename including extension."},
        }, ["file_data", "filename"]),
        "required": ["file_data", "filename"],
    },
    {
        "name": "smart_clip",
        "description": "Clip a stored video into moments and reframe each moment to 9:16, 16:9 or 1:1.",
        "inputSchema": _schema({
            "asset_id": {"type": "string", "description": "Asset ID of the source video."},
            "moments": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "start": {"type": "number"},
                        "end": {"type": "number"},
                        "label": {"type": "string"},
                    },
                    "required": ["start", "end"],
                },
                "description": "Time ranges in seconds to clip.",
            },
            "aspect": {"type": "string", "enum": list(ASPECTS)},
        }, ["asset_id", "moments"]),
        "required": ["asset_id", "moments"],
    },
    {
        "name": "mux_voiceover",
        "description": "Combine a voiceover audio asset with a video asset, replacing or ducking the original audio.",
        "inputSchema": _schema({
            "video_asset_id": {"type": "string"},
            "audio_asset_id": {"type": "string"},
            "mode": {"type": "string", "enum": list(MUX_MODES)},
            "duck_volume": {"type": "number", "description": "0.0 to 1.0 when mode is duck."},
        }, ["video_asset_id", "audio_asset_id"]),
        "required": ["video_asset_id", "audio_asset_id"],
    },
    {
        "name": "stitch_videos",
        "description": "Concatenate two or more video assets in order into one export.",
        "inputSchema": _schema({
            "asset_ids": {"type": "array", "items": {"type": "string"}},
            "width": {"type": "number"},
            "height": {"type": "number"},
            "fps": {"type": "number"},
        }, ["asset_ids"]),
        "required": ["asset_ids"],
    },
    {
        "name": "run_graph",
        "description": "Execute a DAG of source, clip, genImage, voiceover, stitch and export nodes.",
        "inputSchema": _schema({
            "nodes": {"type": "array", "items": {"type": "object"}},
            "edges": {"type": "array", "items": {"type": "object"}},
        }, ["nodes", "edges"]),
        "required": ["nodes", "edges"],
    },
    {
        "name": "list_assets",
        "description": "List stored assets, optionally filtered by type, status or search text.",
        "inputSchema": _schema({
            "type": {"type": "string", "enum": list(ASSET_TYPES)},
            "status": {"type": "string"},
            "search": {"type": "string"},
        }),
        "required": [],
    },
    {
        "name": "list_models",
        "description": "List all backend pipeline models grouped by stage, optionally filtered by type.",
        "inputSchema": _schema({
            "type": {"type": "string"},
        }),
        "required": [],
    },
    {
        "name": "get_asset_content",
        "description": "Return an asset record plus its download path and full download URL.",
        "inputSchema": _schema({
            "asset_id": {"type": "string"},
        }, ["asset_id"]),
        "required": ["asset_id"],
    },
]

TOOL_NAMES = [spec["name"] for spec in TOOL_SPECS]
_SUPPORTED = set(TOOL_NAMES)


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_tool_arguments(name: str, args: dict) -> str | None:
    if name not in _SUPPORTED:
        return f"unknown tool: {name}"
    if not isinstance(args, dict):
        return "arguments must be an object"
    spec = next(s for s in TOOL_SPECS if s["name"] == name)
    for key in spec.get("required", []):
        if key not in args or args[key] in (None, "", []):
            return f"{key} is required"

    for key in ("model", "prompt", "asset_id", "job_id", "video_asset_id",
                "audio_asset_id", "filename", "file_data"):
        if key in args and (not isinstance(args[key], str) or not args[key].strip()):
            return f"{key} must be a non-empty string"
    for key in ("image_url", "resolution", "aspect_ratio", "status", "search", "type"):
        if key in args and args[key] is not None and not isinstance(args[key], str):
            return f"{key} must be a string"
    for key in ("width", "height", "fps", "duration", "duck_volume"):
        if key in args and args[key] is not None and not _is_number(args[key]):
            return f"{key} must be a number"

    if name == "smart_clip":
        if args.get("aspect", "9:16") not in ASPECTS:
            return f"aspect must be one of {', '.join(ASPECTS)}"
        moments = args["moments"]
        if not isinstance(moments, list) or not moments:
            return "moments must be a non-empty list"
        for i, moment in enumerate(moments, 1):
            if not isinstance(moment, dict):
                return f"moment {i} must be an object"
            if not _is_number(moment.get("start")) or not _is_number(moment.get("end")):
                return f"moment {i} needs numeric start and end"
            if moment["end"] <= moment["start"]:
                return f"moment {i} end must be greater than start"
    if name == "mux_voiceover":
        if args.get("mode", "replace") not in MUX_MODES:
            return f"mode must be one of {', '.join(MUX_MODES)}"
        if "duck_volume" in args:
            dv = args["duck_volume"]
            if not _is_number(dv) or not 0 <= dv <= 1:
                return "duck_volume must be between 0.0 and 1.0"
    if name == "stitch_videos":
        ids = args["asset_ids"]
        if not isinstance(ids, list) or len(ids) < 2:
            return "asset_ids must be a list of at least 2 asset IDs"
        if any(not isinstance(x, str) or not x.strip() for x in ids):
            return "asset_ids entries must be non-empty strings"
    if name == "run_graph":
        if not isinstance(args["nodes"], list) or not args["nodes"]:
            return "nodes must be a non-empty list"
        if not isinstance(args["edges"], list):
            return "edges must be a list"
    if name == "generate_video" and "duration" in args and args["duration"] <= 0:
        return "duration must be greater than 0"
    if name == "list_assets" and "type" in args and args["type"] not in ASSET_TYPES:
        return f"type must be one of {', '.join(ASSET_TYPES)}"
    return None


def _decode_upload(args: dict):
    try:
        return base64.b64decode(args["file_data"], validate=True), None
    except (binascii.Error, ValueError):
        return None, "file_data is not valid base64"


def _mime_from_filename(filename: str, kind: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if kind == "video":
        return "video/mp4" if ext in ("", "mp4") else "video/quicktime"
    if ext == "wav":
        return "audio/wav"
    if ext in ("", "mp3"):
        return "audio/mpeg"
    return f"audio/{ext}"


def call_tool(name: str, args: dict, client: BackendClient):
    error = validate_tool_arguments(name, args)
    if error:
        return True, {"error": error}

    if name == "check_health":
        return False, {
            "media_gen": client.health("media_gen"),
            "smart_clipper": client.health("smart_clipper"),
        }

    if name == "generate_image":
        body = {"model": args["model"], "prompt": args["prompt"]}
        if args.get("image_url"):
            body["image_url"] = args["image_url"]
        return _as_tool(client.request(MEDIA_GEN, "POST", "/image/generate", body))

    if name == "list_image_models":
        return _as_tool(client.request(MEDIA_GEN, "GET", "/image/models"))

    if name == "generate_video":
        body = {"model": args["model"], "prompt": args["prompt"]}
        for key in ("image_url", "resolution", "aspect_ratio", "duration"):
            if key in args and args[key] is not None:
                body[key] = args[key]
        return _as_tool(client.request(MEDIA_GEN, "POST", "/video/generate", body))

    if name == "list_video_models":
        return _as_tool(client.request(MEDIA_GEN, "GET", "/video/models"))

    if name == "check_job":
        return _as_tool(client.request(MEDIA_GEN, "GET", "/generate/" + quote(args["job_id"], safe="")))

    if name in ("upload_video", "upload_audio"):
        content, err = _decode_upload(args)
        if err:
            return True, {"error": err}
        filename = args["filename"]
        kind = "video" if name == "upload_video" else "audio"
        path = "/clip/upload" if name == "upload_video" else "/audio/upload"
        mime = _mime_from_filename(filename, kind)
        return _as_tool(client.upload(EITHER, path, filename, content, mime))

    if name == "smart_clip":
        body = {
            "asset_id": args["asset_id"],
            "moments": args["moments"],
            "aspect": args.get("aspect", "9:16"),
        }
        return _as_tool(client.request(CLIPPER, "POST", "/clip", body))

    if name == "mux_voiceover":
        body = {
            "video_asset_id": args["video_asset_id"],
            "audio_asset_id": args["audio_asset_id"],
            "mode": args.get("mode", "replace"),
        }
        if "duck_volume" in args and args["duck_volume"] is not None:
            body["duck_volume"] = args["duck_volume"]
        return _as_tool(client.request(EITHER, "POST", "/voiceover/mux", body))

    if name == "stitch_videos":
        nodes = [
            {"id": f"source-{i}", "type": "source", "data": {"assetId": asset_id}}
            for i, asset_id in enumerate(args["asset_ids"])
        ]
        stitch_data = {k: args[k] for k in ("width", "height", "fps") if k in args and args[k] is not None}
        nodes.append({"id": "stitch", "type": "stitch", "data": stitch_data})
        nodes.append({"id": "export", "type": "export", "data": {}})
        edges = [{"source": f"source-{i}", "target": "stitch"} for i in range(len(args["asset_ids"]))]
        edges.append({"source": "stitch", "target": "export"})
        return _as_tool(client.request(EITHER, "POST", "/graph/run", {"graph": {"nodes": nodes, "edges": edges}}))

    if name == "run_graph":
        body = {"graph": {"nodes": args["nodes"], "edges": args["edges"]}}
        return _as_tool(client.request(EITHER, "POST", "/graph/run", body))

    if name == "list_assets":
        params = {k: args[k] for k in ("type", "status", "search") if args.get(k)}
        qs = ("?" + urlencode(params)) if params else ""
        return _as_tool(client.request(EITHER, "GET", "/assets" + qs))

    if name == "list_models":
        params = {"type": args["type"]} if args.get("type") else {}
        qs = ("?" + urlencode(params)) if params else ""
        return _as_tool(client.request(EITHER, "GET", "/models" + qs))

    if name == "get_asset_content":
        res = client.request(EITHER, "GET", "/assets/" + quote(args["asset_id"], safe=""))
        if not res.get("ok"):
            return True, {"error": res.get("error") or "asset not found"}
        payload = res["result"] if isinstance(res["result"], dict) else {"asset": res["result"]}
        base = client.config.base_url(res["backend"])
        payload = dict(payload)
        payload["download_url"] = f"/api/v1/assets/{args['asset_id']}/content"
        payload["full_url"] = f"{base}/api/v1/assets/{args['asset_id']}/content"
        return False, payload

    return True, {"error": f"unknown tool: {name}"}


def _as_tool(res: dict):
    if res.get("ok"):
        return False, res.get("result")
    return True, {"error": res.get("error") or "backend call failed"}
