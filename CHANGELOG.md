# Changelog

## 0.1.0 - 2026-12-27

- Added a dependency-free stdio MCP server exposing 15 media tools over
  configurable media-gen and smart-clipper HTTP backends.
- Added argument validation, base64 multipart uploads, backend fallback and
  structured tool errors.
- Added an offline workflow plan validator, a tools catalog command and an
  MCP startup self-check.
- Added three synthetic example plans, unit and end-to-end tests with a stub
  HTTP backend, a Hermes Agent skill, and a static docs page.
