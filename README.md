# skrun-skills

Official starter Git Tap registry of containerized Agent Skills for [`skrun`](https://github.com/Toh-ku/skrun).

Each skill bundles:
- **`skill.yaml`** — declarative OCI image, least-privilege sandbox permissions (`network`, `workspace`, `secrets`, CPU/memory quotas), and safe `argv` tool contracts (or `mcp-stdio` passthrough).
- **`SKILL.md`** — zero-loss Agent workflow guidance synced automatically to local AI coding clients (Claude Code, Cursor, Codex, Antigravity, etc.) and exposed as MCP Resources/Prompts.

---

## Quick Start

```bash
# 1. Register this repository as a remote Git Tap in skrun
skrun tap add official https://github.com/Toh-ku/skrun-skills.git

# 2. Browse or search available skills
skrun tap search

# 3. Install skills (validates skill.yaml and syncs SKILL.md)
skrun install official/media-kit
skrun install official/doc-convert
skrun install official/data-query
skrun install official/secret-scan

# 4. Run a tool directly from CLI, or serve all installed skills over unified MCP
skrun run media-kit probe_video --input demo.mp4
skrun serve
```

> To pull the latest skill definitions later, run `skrun tap update official` and re-install the updated skill.

---

## Available Skills

| Skill | Mode | Network | Workspace | Secrets | OCI Image | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| [`media-kit`](./skills/media-kit) | `command` | `none` | `rw` | — | `jrottenberg/ffmpeg:6-alpine` | Video metadata inspection (`ffprobe`), GIF conversion, audio extraction, and MP4 compression without installing FFmpeg locally. |
| [`doc-convert`](./skills/doc-convert) | `command` | `none` | `rw` | — | `pandoc/core:3-alpine` | Offline document conversion across Markdown, DOCX, HTML, RST, EPUB, and plain text via Pandoc 3. |
| [`data-query`](./skills/data-query) | `command` | `none` | `ro` | — | `mikefarah/yq:4` | Read-only querying and format conversion across YAML, JSON, TOML, XML, and CSV files using `yq`. |
| [`secret-scan`](./skills/secret-scan) | `command` | `none` | `ro` | — | `zricethezav/gitleaks:v8.21.2` | Offline, redacted secret-leak auditing for workspace directories and files powered by Gitleaks. |
| [`filesystem-mcp`](./skills/filesystem-mcp) | `mcp-stdio` | `none` | `ro` | — | `mcp/filesystem:latest` | Sandboxed read-only MCP filesystem server restricted strictly to `/workspace`. |
| [`github-mcp`](./skills/github-mcp) | `mcp-stdio` | `allowlist` | `none` | `GITHUB_PERSONAL_ACCESS_TOKEN` | `ghcr.io/github/github-mcp-server:latest` | Official GitHub MCP server with strict domain allowlist (`api.github.com`, `uploads.github.com`) and isolated token injection. |

---

## Using Skills That Require Secrets

For skills declaring `permissions.secrets` (such as `github-mcp`), store secrets in `skrun`'s encrypted local vault—never hardcode tokens in `skill.yaml` or client JSON configs:

```bash
skrun secret set GITHUB_PERSONAL_ACCESS_TOKEN
skrun install official/github-mcp
skrun serve
```

---

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md) for skill packaging standards, security baselines, and local verification steps.
