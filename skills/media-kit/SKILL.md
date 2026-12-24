---
name: media-kit
description: Use when inspecting local video/audio metadata, converting video clips into GIFs, extracting audio tracks, or compressing MP4 videos without installing FFmpeg locally.
---

# Media Kit Workflow

## Execution
- **CLI**: `skrun exec media-kit -- <ffprobe|ffmpeg> [args...]`
- **MCP Gateway**: call `media-kit__exec` with `{"entrypoint": "ffprobe" | "ffmpeg", "args": [...]}`

All commands run offline (`network: none`) with container working directory `/workspace`. Pass clean workspace-relative paths (e.g. `assets/demo.mp4`). Never base64-encode media files or pass host paths outside the workspace.

## Common Commands
- **Probe metadata (JSON)**:
  ```sh
  skrun exec media-kit -- ffprobe -v quiet -print_format json -show_format -show_streams assets/demo.mp4
  ```
- **Convert clip to optimized GIF** (10s, 12fps, 800px wide):
  ```sh
  skrun exec media-kit -- ffmpeg -y -t 10 -i assets/demo.mp4 -vf "fps=12,scale=800:-1:flags=lanczos" out/clip.gif
  ```
- **Extract audio track** (extension picks format: `.mp3`, `.m4a`, `.wav`):
  ```sh
  skrun exec media-kit -- ffmpeg -y -i assets/demo.mp4 -vn -q:a 2 out/audio.mp3
  ```
- **Compress MP4 (H.264/AAC, CRF 28)**:
  ```sh
  skrun exec media-kit -- ffmpeg -y -i assets/demo.mp4 -c:v libx264 -crf 28 -preset medium -c:a aac out/demo-compressed.mp4
  ```

## Operating Procedure
1. **Always probe first**: Before running `ffmpeg` to convert, extract, or compress, inspect the input file with `ffprobe` to confirm duration, resolution, codecs, and whether an audio stream exists.
2. **Guard against oversized GIFs**: If the source video exceeds 30 seconds and the user did not specify a clip length, default to `-t 10` (`fps=12`, `scale=800:-1`) and clearly tell the user that only the first 10 seconds were converted.
3. **Never overwrite inputs & ensure output parent directories exist**: Write outputs to a distinct relative path (e.g. `out/clip.gif`) rather than overwriting the original file unless explicitly requested. Make sure any target subdirectory (such as `out/`) exists before invoking FFmpeg, as FFmpeg does not auto-create missing parent directories.
