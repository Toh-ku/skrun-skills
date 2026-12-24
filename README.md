# skrun-skills

Official starter Git Tap registry of containerized Agent Skills for [`skrun`](https://github.com/Toh-ku/skrun).

Every skill in this repository packages:
- **`skill.yaml`** — declarative OCI image, non-shell binary allowlist (`entrypoints`), and least-privilege sandbox permissions (`network`, `workspace`, `secrets`, CPU/memory/`/tmp`/`/dev/shm`/PID/timeout limits).
- **`SKILL.md` (+ optional `references/` & `assets/`)** — zero-loss Agent workflow guidance synced automatically as read-only static docs to `~/.agents/skills/<name>/` (with zero host executable shims) and exposed via `skrun`'s unified MCP gateway (`Resources` and `Prompts`).

> **Runtime Repository**: [`Toh-ku/skrun`](https://github.com/Toh-ku/skrun)  
> **Skill Developer Guide**: [`docs/skill-developer-guide.md`](./docs/skill-developer-guide.md) | **Contributing**: [`CONTRIBUTING.md`](./CONTRIBUTING.md)

---

## Quick Start

### 1. Install via Remote Git Tap (Recommended)

```bash
# Register this repository as the "official" Git Tap in skrun
skrun tap add official https://github.com/Toh-ku/skrun-skills.git

# Browse or search available skills
skrun tap search
skrun tap search video

# Install skills (reviews permissions & syncs SKILL.md + references/assets)
skrun install official/media-kit
skrun install official/doc-convert
skrun install official/data-query
skrun install official/secret-scan

# Verify installed skills
skrun list
```

### 2. Run Skills from CLI (`skrun exec`) or Connect Your AI Client

- **Direct CLI execution** (100% inside the sandboxed container, raw `argv`, no shell evaluation):
  ```bash
  # Inspect allowed entrypoints for a skill
  skrun exec media-kit

  # Execute inside the sandbox (container working directory is /workspace)
  skrun exec data-query -- yq eval keys config.yaml
  skrun exec media-kit -- ffprobe -v quiet -print_format json -show_format -show_streams demo.mp4
  skrun exec doc-convert -- pandoc docs/spec.docx -t plain --wrap=none
  skrun exec secret-scan -- gitleaks detect --source /workspace --no-git --no-banner --redact --exit-code 0 --report-format json --report-path /dev/stdout
  ```
- **Unified MCP Gateway** (exposes one `<skill>__exec` tool per installed skill + `skill://<name>/SKILL.md` Resources/Prompts):
  ```bash
  # Connect Claude, Cursor, Codex, or Gemini in one command (creates .skrun.bak backup)
  skrun client connect cursor --sync-skills

  # Or run the unified MCP gateway directly
  skrun serve
  ```

### 3. Keep Your Tap Up to Date

```bash
skrun tap update official
skrun install official/media-kit
```

### 4. Local Checkout / Offline Development

If you cloned `skrun-skills` alongside `skrun` for local authoring or testing, install directly from disk without pushing to GitHub:

```bash
skrun install ./skills/media-kit
# Or treat ./skills as a local tap root:
skrun install --tap ./skills media-kit
```

---

## Available Skills

| Skill | Entrypoints | Network | Workspace | Secrets | OCI Image | Capabilities |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| [`media-kit`](./skills/media-kit) | `ffprobe`, `ffmpeg` | `none` | `rw` | — | `jrottenberg/ffmpeg:6-alpine` | Offline video/audio probing, GIF conversion, audio extraction, and MP4 compression without local FFmpeg |
| [`doc-convert`](./skills/doc-convert) | `pandoc` | `none` | `rw` | — | `pandoc/core:3-alpine` | Offline Pandoc 3 conversion across Markdown, DOCX, HTML, RST, EPUB, and plain text |
| [`data-query`](./skills/data-query) | `yq` | `none` | `ro` | — | `mikefarah/yq:4` | Read-only offline querying & format conversion across YAML, JSON, TOML, XML, and CSV |
| [`secret-scan`](./skills/secret-scan) | `gitleaks` | `none` | `ro` | — | `zricethezav/gitleaks:v8.21.2` | Offline, read-only, redacted secret-leak auditing powered by Gitleaks |

---

## Using Skills That Require Secrets

`skrun` enforces strict per-skill secret isolation (AES-256-GCM vault). A global secret is **not** injected into any container until explicitly scoped or granted to that skill:

```bash
# Option A (Recommended): store a secret scoped exclusively to one skill
skrun secret set MY_API_TOKEN --skill my-skill

# Option B: store as a global secret, then explicitly grant access
skrun secret set MY_API_TOKEN
skrun secret grant MY_API_TOKEN --skill my-skill

# Inspect grant metadata (secret values are never printed)
skrun secret list
```

> Never hardcode tokens in `skill.yaml`, `SKILL.md`, or client JSON configs.

---

## Authoring & Contributing Skills

- Read [`docs/skill-developer-guide.md`](./docs/skill-developer-guide.md) for the complete `skill.yaml` schema reference, OCI image compatibility rules, multi-document `SKILL.md` + `references/` authoring guide, and isolated local testing steps with `skrun`.
- See [`CONTRIBUTING.md`](./CONTRIBUTING.md) for directory conventions, security baselines, and PR checklist.
