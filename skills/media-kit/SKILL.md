---
name: media-kit
description: Use when inspecting local video/audio metadata, converting video clips into GIFs, extracting audio tracks, or compressing MP4 videos without installing FFmpeg locally.
---

# Media Kit Workflow

## Operating Procedure
1. **Always probe first**: Before running `media-kit__to_gif`, `media-kit__extract_audio`, or `media-kit__compress_video`, call `media-kit__probe_video` on the input file to confirm duration, resolution, codecs, and whether an audio stream exists.
2. **Guard against oversized GIFs**: If the source video exceeds 30 seconds and the user did not specify a clip length, default `duration` to `10` seconds (`fps: 12`, `width: 800`) and clearly tell the user that only the first 10 seconds were converted.
3. **Never overwrite inputs & ensure output parent directories exist**: Write outputs to a distinct relative path (e.g. `out/clip.gif` or `video-compressed.mp4`) rather than overwriting the original file unless the user explicitly asks to replace it. Make sure any target subdirectory (such as `out/`) exists before invoking FFmpeg, as FFmpeg does not auto-create missing parent directories.
4. **Workspace-relative paths only**: Pass clean relative paths inside the workspace (e.g. `assets/demo.mp4`). Never base64-encode media files or pass absolute host paths.
