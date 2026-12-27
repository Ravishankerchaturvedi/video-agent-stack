# Examples

Three synthetic workflow plans written for this repository. They describe tool
calls only: asset IDs (`asset_demo_001` and so on) are invented placeholders,
and model identifiers (`image-model`, `video-model`) are placeholders to replace
with IDs returned by `list_image_models` and `list_video_models` on your own
media-gen backend.

| Plan | Tools | What it demonstrates |
| --- | --- | --- |
| `vertical-clip.json` | `smart_clip` | Cutting two moments and reframing to 9:16 |
| `voiceover-mux.json` | `mux_voiceover` | Ducking original audio under a narration track |
| `image-to-video.json` | `generate_image`, `generate_video`, `check_job`, `stitch_videos` | A multi-step generation and assembly workflow |

No client, personal or contact data appears in any plan. Validate any of them
offline:

```bash
video-agent-stack plan examples/vertical-clip.json --json
video-agent-stack plan examples/voiceover-mux.json --json
video-agent-stack plan examples/image-to-video.json --json
```
