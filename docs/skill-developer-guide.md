# Skill Developer Guide (`skrun-skills`)

This guide explains how to author, harden, test, and publish containerized Agent Skills for [`skrun`](https://github.com/Toh-ku/skrun) — either by contributing to the official `skrun-skills` repository or by hosting your own private/team Git Tap.

---

## 1. Repository & Package Layout

A `skrun` Git Tap repository stores each skill in its own directory under `skills/<skill-name>/` (if a repository has no top-level `skills/` folder, `skrun` falls back to scanning top-level `<skill-name>/` directories):

```text
skrun-skills/
└── skills/
    └── <skill-name>/
        ├── skill.yaml    # Required: OCI image, sandbox permissions, and tool contract
        ├── SKILL.md      # Required: Agent workflow instructions (non-empty)
        └── Dockerfile    # Optional: only when publishing a custom OCI image
```

### Naming Rules

- `<skill-name>` and every tool name must match `^[a-z0-9][a-z0-9_-]{0,63}$`.
- Double underscores (`__`) are **forbidden** in skill names, tool names, and tap names because `skrun`'s unified MCP gateway reserves `<skill>__<tool>` for tool namespacing.
- The directory name under `skills/` must match `name:` inside `skill.yaml`.

---

## 2. Complete `skill.yaml` Specification

`skrun` supports two execution modes:

1. **`mode: command` (default)** — Wraps any existing CLI container image (FFmpeg, Pandoc, yq, Gitleaks, etc.) with zero wrapper code by rendering structured `argv` templates and reusing warm-pool containers.
2. **`mode: mcp-stdio`** — Runs a containerized MCP server directly over attached stdin/stdout (`Tty: false`, demuxed via `stdcopy.StdCopy`), dynamically exposing its tools through `skrun serve`.

### Reference Schema

```yaml
name: my-skill                          # Required: lowercase identifier, no "__"
version: 1.0.0                          # Recommended: SemVer
description: Short summary of the skill # Shown in `skrun tap search` & MCP descriptions
image: alpine:3.21                      # Required: OCI image reference (pin a version tag)
digest: sha256:...                      # Optional: sha256:<64 lowercase hex chars> for pinning
mode: command                           # Optional: "command" (default) or "mcp-stdio"

# Only valid when mode == "mcp-stdio"; overrides image ENTRYPOINT/CMD cleanly:
# command:
#   - node
#   - /app/dist/index.js
#   - /workspace

permissions:                            # Secure-by-default: omitted fields deny access
  network: none                         # "none" (default) | "allowlist" | "full"
  allowed_domains: []                   # Required iff network == "allowlist" (e.g. api.github.com, *.example.com)
  workspace: none                       # "none" (default) | "ro" | "rw"
  secrets: []                           # Uppercase env var whitelist (^[A-Z_][A-Z0-9_]{0,127}$)
  memory_mb: 512                        # Default: 512 (MemorySwap is locked equal to Memory)
  cpus: 1.0                             # Default: 1.0

# Required (at least 1 tool) when mode == "command"; typically omitted for mode == "mcp-stdio":
tools:
  - name: inspect_file
    description: Describe what this tool does and what it returns.
    inputs:
      input:
        type: file                      # "string" | "integer" | "boolean" | "file"
        access: ro                      # Only for type: file -> "ro" (default) | "rw"
        required: true                  # Default: false
        description: Relative path inside /workspace.
      limit:
        type: integer
        default: 20
        description: Maximum items to return.
    command:                            # Structured argv array (Go text/template, missingkey=error)
      - my-cli
      - --limit
      - "{{.limit}}"
      - /workspace/{{.input}}
```

### Template & Validation Rules

- **No shell evaluation**: `skrun` statically rejects `sh -c "...{{.param}}..."`, `bash -c`, `cmd /c`, and `powershell -Command` patterns containing template expressions to prevent command injection. Always pass arguments as distinct `argv` elements.
- **File inputs (`type: file`)**:
  - `skrun` normalizes paths to clean POSIX relative paths, blocks absolute paths, drive prefixes, `../` traversals, and symlink/junction escapes before execution.
  - Reference file parameters inside `command` as `/workspace/{{.param}}`.
  - If any input declares `access: rw`, the skill's `permissions.workspace` must be `rw`.
  - If any input has `type: file`, `permissions.workspace` cannot be `none`.
- **Template types**: In YAML, quote template tokens that represent numbers or standalone values (e.g., `"{{.duration}}"`, `"{{.expression}}"`) so YAML parses them as strings rather than nested maps.

---

## 3. OCI Image & Sandbox Compatibility

Every container launched by `skrun` runs under strict hardening:
- `CapDrop: ["ALL"]`
- `Privileged: false`
- `SecurityOpt: ["no-new-privileges:true"]`
- `ReadonlyRootfs: true` with `/tmp` mounted as `tmpfs` (`rw,noexec,nosuid,size=64m`)
- `PidsLimit: 256`
- Host workspace (when `workspace: ro` or `rw`) bind-mounted at `/workspace` (also used as `WorkingDir`; falls back to `/tmp` when `workspace: none`).

### Checklist for `mode: command` Images

1. **Shell & `sleep` required**: Warm-pool containers override `Entrypoint` with `/bin/sh -c "trap 'exit 0' TERM INT; while :; do sleep 3600; done"`. Choose Alpine or Debian-based images that include `/bin/sh` and `sleep`; avoid `scratch` or distroless images for `mode: command`.
2. **Read-only root filesystem**: Tools must not write caches or temporary files outside `/tmp` or `/workspace` (when `rw`).
3. **Missing output parent directories**: CLI tools like `ffmpeg` and `pandoc` do not automatically create missing subdirectories (e.g. `out/`). Document this clearly in `SKILL.md` so the Agent creates or chooses an existing output directory.
4. **Pin versions**: Prefer explicit tags (`pandoc/core:3-alpine`, `zricethezav/gitleaks:v8.21.2`) and optionally `digest: sha256:...`.

### Checklist for `mode: mcp-stdio` Images

1. **Pure JSON-RPC on `stdout`**: The server must speak MCP JSON-RPC 2.0 on `stdin`/`stdout` and send all diagnostic logs to `stderr`.
2. **No TTY**: `skrun` attaches with `Tty: false` and `OpenStdin: true`.
3. **Explicit `command` override (when needed)**: If the image requires positional arguments (like `mcp/filesystem` needing `/workspace`), specify the top-level `command` argv array in `skill.yaml`. If the image already defaults to stdio (like `ghcr.io/github/github-mcp-server`), you can omit `command`.

---

## 4. Writing High-Signal `SKILL.md` Workflows

`SKILL.md` is synced directly to `~/.agents/skills/<name>/SKILL.md` and exposed via MCP `resources/read` (`skill://<name>/SKILL.md`) and `prompts/get` (`<name>`). Keep it concise, actionable, and tool-aware:

```markdown
---
name: my-skill
description: Use when <clear trigger condition> without installing <tool> locally.
---

# My Skill Workflow

## Operating Procedure
1. **Inspect before mutating**: Call `my-skill__inspect_file` first so you do not guess structure.
2. **Use workspace-relative paths**: Pass clean relative paths (e.g. `docs/input.md`). Never base64-encode files.
3. **Respect sandbox constraints**: Mention offline (`network: none`), read-only (`workspace: ro`), or required secret setup (`skrun secret set <KEY> --skill <name>`) when relevant.
```

Tips:
- Always include YAML frontmatter with `name` and `description` so AI clients can perform progressive discovery.
- Refer to MCP tools using their exact gateway-namespaced names: `<skill>__<tool>` (e.g., `media-kit__probe_video`).
- Document non-obvious runtime limitations (for example, `pandoc/core` lacking LaTeX for `.pdf` output, or tools needing pre-existing output directories).

---

## 5. Security & Secret Isolation Guidelines

1. **Network**: Default to `network: none`. Only use `network: allowlist` with the minimal list of domains required (e.g. `api.github.com`, `uploads.github.com`). Avoid `network: full` unless strictly unavoidable.
2. **Workspace**: Use `none` for pure API skills (`github-mcp`), `ro` for read/query/audit skills (`data-query`, `secret-scan`, `filesystem-mcp`), and `rw` only when the skill must write files (`media-kit`, `doc-convert`).
3. **Secrets**:
   - Declare only the exact environment variable names in `permissions.secrets`.
   - In `SKILL.md`, instruct users to store secrets via `skrun secret set <KEY> --skill <skill-name>` (or `skrun secret set <KEY>` + `skrun secret grant <KEY> --skill <skill-name>`).
   - Never ask users to paste tokens into `skill.yaml` or AI client JSON files.

---

## 6. Local Validation & Joint Debugging with `skrun`

Always test new or updated skills in an **isolated `SKRUN_HOME`** so your personal `~/.skrun` and `~/.agents/skills` stay untouched.

### PowerShell (Windows)

```powershell
$env:SKRUN_HOME = "$PWD\.tmp-test\home"
$env:SKRUN_AGENTS_SKILLS_DIR = "$PWD\.tmp-test\agents"

# 1. Validate skill.yaml, security invariants, and SKILL.md sync
skrun install -y .\skills\my-skill
skrun list

# 2. Verify CLI parameter schema and execution (mode: command)
skrun run my-skill
skrun run my-skill inspect_file --help
skrun run my-skill inspect_file --input sample.yaml

# 3. Verify path traversal protection and audit logging
skrun run my-skill inspect_file --input ..\..\etc\passwd
skrun audit --skill my-skill --limit 5

# 4. Verify secrets (if permissions.secrets is declared)
'dummy-token' | skrun secret set MY_API_KEY --skill my-skill --stdin
skrun secret list --skill my-skill

# 5. Clean up
skrun remove my-skill
```

### Bash / Zsh (macOS / Linux)

```bash
export SKRUN_HOME="$PWD/.tmp-test/home"
export SKRUN_AGENTS_SKILLS_DIR="$PWD/.tmp-test/agents"

skrun install -y ./skills/my-skill
skrun list
skrun run my-skill inspect_file --input sample.yaml
skrun audit --skill my-skill --limit 5
skrun remove my-skill
```

### Verifying MCP Gateway Exposure (`skrun serve`)

With your skill installed in the isolated `SKRUN_HOME`, start `skrun serve` (stdio or `--transport http`) and verify:
- `tools/list` exposes every `mode: command` tool as `<skill>__<tool>` (and dynamically discovers upstream tools for `mode: mcp-stdio` when Docker is running).
- `resources/list` includes `skill://<skill>/SKILL.md` and `resources/read` returns your workflow content.
- `prompts/list` includes `<skill>`.

---

## 7. Hosting Your Own Community or Team Git Tap

Any Git repository following the `skills/<skill-name>/{skill.yaml,SKILL.md}` layout works as a `skrun` Git Tap:

```bash
# HTTPS or SSH URLs are supported (http://, file://, and git remote helpers are blocked by ADR-0014)
skrun tap add team https://github.com/your-org/team-skrun-skills.git
skrun tap add private git@github.com:your-org/private-skills.git --branch main

# Search and install using explicit <tap>/<skill> namespace
skrun tap search
skrun install team/my-skill

# Pull latest updates
skrun tap update team
```

> If two registered taps define a skill with the same name, `skrun install <skill>` fails closed and asks you to qualify it explicitly as `<tap>/<skill>` to prevent supply-chain confusion.
