# video-agent-stack

[![tests](https://github.com/Ravishankerchaturvedi/video-agent-stack/actions/workflows/tests.yml/badge.svg)](https://github.com/Ravishankerchaturvedi/video-agent-stack/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![mcp](https://img.shields.io/badge/MCP-stdio-0b6b5f)

**Put a local media generation and smart clipping stack behind one MCP stdio server, with a dependency-free tool catalog and offline workflow plan validator.**

## Problem

An AI agent that makes video needs to discover media tools, know what arguments
each tool accepts and hand work to separate generation and clipping services
without bespoke glue code. Wiring each agent to every backend and every model
vendor repeats the same wrappers and hides the real interface. `video-agent-stack`
exposes one stdio MCP server over a media-gen HTTP backend and a smart-clipper
HTTP backend, ships a machine-readable catalog of 15 tools, and validates
multi-step workflow plans offline before an agent spends time on backend calls.
It uses only the Python standard library: no Node runtime, no lockfile, no API
key handling and no vendor SDK.

## Install

Requires Python 3.10+.

```bash
pip install git+https://github.com/Ravishankerchaturvedi/video-agent-stack
```

Use it as a Hermes Agent skill:

```bash
hermes skills install https://raw.githubusercontent.com/Ravishankerchaturvedi/video-agent-stack/main/skills/video-agent-stack/SKILL.md
```

## Quickstart

Validate a workflow plan offline:

```bash
video-agent-stack plan examples/vertical-clip.json --json
```

Real output (run on 2026-12-27):

```json
{
  "ok": true,
  "name": "vertical-clip",
  "step_count": 1,
  "tools": [
    "smart_clip"
  ],
  "steps": [
    {
      "tool": "smart_clip",
      "args": {
        "asset_id": "asset_demo_001",
        "moments": [
          {
            "start": 0,
            "end": 4,
            "label": "hook"
          },
          {
            "start": 8,
            "end": 12,
            "label": "demo"
          }
        ],
        "aspect": "9:16"
      },
      "id": "cut"
    }
  ],
  "description": "Cut two short moments from a landscape asset and reframe them to 9:16.",
  "source": "examples/vertical-clip.json"
}
```

Prove the MCP server starts and lists its tools:

```bash
video-agent-stack mcp --check --json
```

Real output (run on 2026-12-27):

```json
{
  "ok": true,
  "server": {
    "name": "video-agent-stack",
    "version": "0.1.0"
  },
  "protocol_version": "2025-06-18",
  "tool_count": 15,
  "tools": [
    "check_health",
    "generate_image",
    "list_image_models",
    "generate_video",
    "list_video_models",
    "check_job",
    "upload_video",
    "upload_audio",
    "smart_clip",
    "mux_voiceover",
    "stitch_videos",
    "run_graph",
    "list_assets",
    "list_models",
    "get_asset_content"
  ],
  "process_exit": 0
}
```

## How it works

- `video-agent-stack mcp` speaks JSON-RPC 2.0 over newline-delimited stdin and
  stdout: `initialize`, `notifications/initialized`, `ping`, `tools/list` and
  `tools/call`. It has no HTTP server and makes no network call until a tool is
  called. Run it with `MEDIA_GEN_URL` and `SMART_CLIPPER_URL` set in the
  environment (or in the MCP client config) when the backend services are up.
- The tool layer exposes 15 tools across two configurable HTTP backends:
  media-gen (`MEDIA_GEN_URL`, default `http://127.0.0.1:3201`) for image and
  video generation, job polling, model and asset listing; smart-clipper
  (`SMART_CLIPPER_URL`, default `http://127.0.0.1:3202`) for clipping and
  reframing. Upload, mux, stitch, graph, asset and model tools fall back from
  media-gen to smart-clipper when the first stops at an unreachable host or a
  non-2xx response.
- Tool arguments are checked before any request is sent: required fields,
  numeric ranges, aspect and mux enums, moment ordering, a minimum of two clips
  for stitching and valid base64 for uploads. `upload_video` and `upload_audio`
  decode base64 and send multipart form data to `/api/v1/clip/upload` and
  `/api/v1/audio/upload`; JSON tools call `/api/v1/...` paths and `check_health`
  reads `/health` on both backends.
- `video-agent-stack plan FILE --json` reads a JSON plan with a `name` and a
  non-empty `steps` list, each `{tool, args, id?}`, and validates every step
  against the same schemas the MCP tools use. It is offline and returns the
  normalized plan, step count and tool order.
- `video-agent-stack tools --json` prints the catalog with names, descriptions
  and required arguments. `video-agent-stack mcp --check` spawns the server as a
  subprocess, performs `initialize` and `tools/list` over stdio, then prints the
  server info and tool names.
- The package has no third-party dependencies, writes no state and sends no
  telemetry.

## Use it with AI agents

Every command that reports a result prints one JSON object when `--json` is
passed, and the MCP endpoint returns each tool result as a text content block
holding JSON plus an `isError` flag. The exit codes are small and stable:

- Exit code `0` means the command validated the plan, listed the tools, or
  completed the MCP startup handshake; the JSON `ok` field is true.
- Exit code `2` means bad input: a missing or unreadable plan file, invalid JSON,
  an invalid plan step, an unknown aspect or mux mode, or a failed MCP self-check.
  The JSON carries `{"ok": false, "error": "..."}`.

Connect an MCP-capable client by pointing it at the installed command:

```json
{
  "mcpServers": {
    "video-agent-stack": {
      "command": "video-agent-stack",
      "args": ["mcp"],
      "env": {
        "MEDIA_GEN_URL": "http://127.0.0.1:3201",
        "SMART_CLIPPER_URL": "http://127.0.0.1:3202"
      }
    }
  }
}
```

Call sequence for an agent: `initialize`, `tools/list`, then `tools/call` with
`{ "name": "...", "arguments": {...} }`. Unknown tools return a JSON-RPC error
with code `-32602`; unknown methods return `-32601`; invalid tool arguments
return an `isError` result whose text holds the reason. Backend failures are
returned as `isError` results with the unreachable URL or HTTP status, not as a
crashed server. Use `check_health` first, read `list_image_models` or
`list_video_models` instead of guessing model IDs, and validate a plan with
`video-agent-stack plan` before executing its steps.

## Limits

- The media-gen and smart-clipper HTTP services are separate programs. This
  package is the MCP tool layer and plan validator; it does not generate media
  or run ffmpeg itself.
- The default endpoints are plain local HTTP with no authentication, TLS or
  multi-tenant isolation. Do not expose the backends to an untrusted network
  without your own gateway.
- `plan` validates structure and tool arguments only. It does not execute steps,
  resolve asset IDs, poll jobs or guarantee that a model exists on a backend.
- The bundled examples use invented asset IDs and placeholder model names; the
  plan checker never calls a model.
- Paths in the tool contract follow the `/api/v1` layout used by the two
  backends. A backend with different routes needs a small adapter in front of
  it.
- Server concurrency is one JSON-RPC message at a time over stdio; there is no
  SSE transport, queue persisting, retry loop or cost tracking.

## About

Built by Ravi Shanker Chaturvedi at RAD Media, Mumbai. video-agent-stack comes from the Make step where one agent-facing tool layer replaced separate media generation and smart clipping wrappers; we build AI systems for growing businesses. Questions, bugs or a custom build: open an issue.
