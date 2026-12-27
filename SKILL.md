---
name: video-agent-stack
description: Expose local media generation and smart clipping backends to any MCP-capable AI agent through one stdio server and an offline workflow plan validator. Use when an agent needs to discover media tools, validate a multi-step plan, or connect to media-gen and smart-clipper over HTTP.
---

# video-agent-stack

Run `video-agent-stack mcp --check --json` to prove the stdio MCP server starts,
`video-agent-stack plan plan.json --json` to validate a workflow plan offline,
and `video-agent-stack mcp` to serve tools to an MCP client. The full skill
procedure lives at `skills/video-agent-stack/SKILL.md`.
