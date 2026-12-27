---
name: video-agent-stack
description: Expose local media generation and smart clipping backends to any MCP-capable AI agent through one stdio server and an offline workflow plan validator. Use when an agent needs to discover media tools, validate a multi-step plan, or connect to media-gen and smart-clipper over HTTP.
version: 0.1.0
author: Ravi Shanker Chaturvedi
license: MIT
platforms: [linux, macos, windows]
tags: [mcp, video, media-generation, smart-clipper, ai-agents, hermes-skill]
metadata:
  hermes:
    tags: [MCP, Video, Media-Generation, Smart-Clipper, AI-Agents]
---

# video-agent-stack

Connect an agent to a local media production stack through one stdio MCP server.
The server exposes 15 tools over two configurable HTTP backends (media-gen and
smart-clipper) and can validate a multi-step workflow plan offline before any
backend call is made.

## When to Use

Use this skill when an agent needs image or video generation, smart clipping,
voiceover muxing, stitching or asset listing through a single MCP tool layer.
Use the `plan` command when you want to check a workflow's tool names and
arguments before executing it. Do not use it to run paid model calls by itself,
bypass backend access controls or upload private footage without approval.

## Prerequisites

Install the package and make sure the two backend services are running:

```bash
pip install git+https://github.com/Ravishankerchaturvedi/video-agent-stack
export MEDIA_GEN_URL=http://127.0.0.1:3201
export SMART_CLIPPER_URL=http://127.0.0.1:3202
```

## Procedure

1. Prove the server starts and see the tool names:

```bash
video-agent-stack mcp --check --json
```

2. Validate a plan before running it:

```bash
video-agent-stack plan examples/vertical-clip.json --json
```

A plan is a JSON object with a `name`, optional `description` and a non-empty
`steps` list. Each step has a `tool`, an `args` object and an optional `id`.
Valid tools are `check_health`, `generate_image`, `list_image_models`,
`generate_video`, `list_video_models`, `check_job`, `upload_video`,
`upload_audio`, `smart_clip`, `mux_voiceover`, `stitch_videos`, `run_graph`,
`list_assets`, `list_models` and `get_asset_content`.

3. Register the server with an MCP client as `video-agent-stack mcp`. The client
   performs `initialize`, then `tools/list`, then `tools/call` with
   `{"name": "...", "arguments": {...}}`.

4. Start with `check_health`. If a backend reports false, fix the URL or start
   the service before calling generation or clipping tools.

5. Query `list_image_models` or `list_video_models` and pass a real model ID to
   `generate_image` or `generate_video`. For `generate_video`, keep the returned
   `job_id` and poll `check_job` until the job finishes.

6. For clipping, upload the source with `upload_video`, then call `smart_clip`
   with `moments` (each `start` before `end`) and `aspect` one of `9:16`, `16:9`
   or `1:1`. Use `mux_voiceover` with `mode` `replace` or `duck`, and
   `stitch_videos` with at least two asset IDs.

7. Branch on the exit code of CLI commands: `0` means ok; `2` means bad input,
   unreadable JSON, an invalid plan step or a failed self-check. Read the JSON
   `ok` field and the error message. Over MCP, inspect `isError` on each tool
   result and parse the JSON text content.

## Rules

- Validate every asset ID against the backend's own asset listing; do not
  invent IDs or claim a render exists before a tool reports it.
- Treat model IDs as backend-specific. Query the model lists instead of assuming
  a provider or model name.
- Never place API keys, tokens or credentials inside a plan, MCP config example
  or shared output. The server does not store or forward credentials.
- Keep uploads to footage you are allowed to send to the configured backend.
- Report backend errors verbatim; an unreachable service or non-2xx response is
  a real failure, not an empty success.
- Use `plan` as a structural check only; it does not execute steps or guarantee
  backend results.
