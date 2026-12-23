# skrun-skills

Official starter Git Tap registry of containerized Agent Skills for [`skrun`](https://github.com/Toh-ku/skrun).

Every skill in this repository packages:
- **`skill.yaml`** — declarative OCI image, least-privilege sandbox permissions (`network`, `workspace`, `secrets`, CPU/memory quotas), and structured `argv` tool contracts (or `mcp-stdio` container passthrough).
- **`SKILL.md`** — zero-loss Agent workflow guidance synced automatically to local AI coding clients (`~/.agents/skills` and optional per-client directories) and exposed via `skrun`'s unified MCP gateway (`Resources` and `Prompts`).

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

# Install command-mode and mcp-stdio skills (reviews permissions & syncs SKILL.md)
skrun install official/media-kit
skrun install official/doc-convert
skrun install official/data-query
skrun install official/secret-scan
skrun install official/filesystem-mcp

# Verify installed skills
skrun list
```

### 2. Run Skills from CLI or Connect Your AI Client

- **Command-mode skills** (`media-kit`, `doc-convert`, `data-query`, `secret-scan`) work directly from the CLI **and** over the unified MCP gateway:
  ```bash
  skrun run data-query list_keys --input config.yaml
  skrun run media-kit probe_video --input demo.mp4
  skrun run secret-scan scan_workspace
  ```
- **MCP-stdio skills** (`filesystem-mcp`, `github-mcp`) expose dynamic tools through `skrun`'s unified MCP gateway:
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

| Skill | Mode | Network | Workspace | Secrets | OCI Image | Tools / Capabilities |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| [`media-kit`](./skills/media-kit) | `command` | `none` | `rw` | — | `jrottenberg/ffmpeg:6-alpine` | `probe_video`, `to_gif`, `extract_audio`, `compress_video` (FFmpeg & ffprobe without local install) |
| [`doc-convert`](./skills/doc-convert) | `command` | `none` | `rw` | — | `pandoc/core:3-alpine` | `convert`, `to_markdown`, `to_html`, `extract_text` (offline Pandoc 3 conversion across MD/DOCX/HTML/RST/EPUB) |
| [`data-query`](./skills/data-query) | `command` | `none` | `ro` | — | `mikefarah/yq:4` | `query`, `to_json`, `to_yaml`, `list_keys` (read-only querying & format conversion across YAML/JSON/TOML/XML/CSV) |
| [`secret-scan`](./skills/secret-scan) | `command` | `none` | `ro` | — | `zricethezav/gitleaks:v8.21.2` | `scan_workspace`, `scan_path` (offline, redacted secret-leak auditing powered by Gitleaks) |
| [`filesystem-mcp`](./skills/filesystem-mcp) | `mcp-stdio` | `none` | `ro` | — | `mcp/filesystem:latest` | Dynamic MCP tools — sandboxed read-only filesystem server strictly confined to `/workspace` |
| [`github-mcp`](./skills/github-mcp) | `mcp-stdio` | `allowlist` | `none` | `GITHUB_PERSONAL_ACCESS_TOKEN` | `ghcr.io/github/github-mcp-server:latest` | Dynamic MCP tools — official GitHub MCP server restricted to `api.github.com` & `uploads.github.com` |

---

## Using Skills That Require Secrets (`github-mcp`)

`skrun` enforces strict per-skill secret isolation (AES-256-GCM vault). A global secret is **not** injected into any container until explicitly scoped or granted to that skill:

```bash
# Option A (Recommended): store the token scoped exclusively to github-mcp
skrun secret set GITHUB_PERSONAL_ACCESS_TOKEN --skill github-mcp

# Option B: store as a global secret, then explicitly grant access to github-mcp
skrun secret set GITHUB_PERSONAL_ACCESS_TOKEN
skrun secret grant GITHUB_PERSONAL_ACCESS_TOKEN --skill github-mcp

# Install and serve over the unified MCP gateway
skrun install official/github-mcp
skrun serve
```

> Never hardcode tokens in `skill.yaml`, `SKILL.md`, or client JSON configs. Use `skrun secret list` to verify grant metadata (secret values are never printed).

---

## Authoring & Contributing Skills

- Read [`docs/skill-developer-guide.md`](./docs/skill-developer-guide.md) for the complete `skill.yaml` schema reference, OCI image compatibility rules, `SKILL.md` workflow authoring guide, and isolated local testing steps with `skrun`.
- See [`CONTRIBUTING.md`](./CONTRIBUTING.md) for directory conventions, security baselines, and PR checklist.
