# Skill Developer Guide (`skrun-skills`)

This guide explains how to author, harden, test, and publish containerized Agent Skills for [`skrun`](https://github.com/Toh-ku/skrun) — either by contributing to the official `skrun-skills` repository or by hosting your own private/team Git Tap.

---

## 1. Repository & Package Layout

A `skrun` Git Tap repository stores each skill in its own directory under `skills/<skill-name>/` (if a repository has no top-level `skills/` folder, `skrun` falls back to scanning top-level `<skill-name>/` directories):

```text
skrun-skills/
└── skills/
    └── <skill-name>/
        ├── skill.yaml     # Required: OCI image, entrypoints allowlist, and sandbox permissions
        ├── SKILL.md       # Required: Agent workflow instructions (non-empty)
        ├── references/    # Optional: progressive-disclosure Markdown guides (synced to clients)
        ├── assets/        # Optional: static non-executable assets (synced to clients)
        └── Dockerfile     # Optional: only when publishing a custom OCI image (never synced)
```

### Naming & Sync Rules

- `<skill-name>` must match `^[a-z0-9][a-z0-9_-]{0,63}$`.
- Double underscores (`__`) are **forbidden** in skill names and tap names because `skrun`'s unified MCP gateway reserves `<skill>__exec` for tool namespacing.
- The directory name under `skills/` must match `name:` inside `skill.yaml` and `name:` in `SKILL.md`'s YAML frontmatter.
- `skrun install` syncs `SKILL.md` plus any regular files under `references/` and `assets/` with mode `0o644` (stripping execute bits and rejecting symlinks). Files like `skill.yaml`, `Dockerfile`, `bin/`, and `scripts/` are **never** synced to host client directories — all execution happens 100% inside the container.

---

## 2. Complete `skill.yaml` Specification

`skrun` uses a single unified execution model (ADR-0015..0018): every skill declares an OCI image, a non-shell binary allowlist (`entrypoints`), and least-privilege sandbox `permissions`. Both `skrun exec` (CLI) and `<skill>__exec` (MCP Gateway) execute whitelisted entrypoints directly as raw `argv` arrays inside warm-pool containers with zero shell evaluation.

### Reference Schema

```yaml
name: my-skill                          # Required: lowercase identifier, no "__"
version: 1.0.0                          # Required in skrun-skills: SemVer string
description: Short summary of the skill # Shown in `skrun tap search` & MCP descriptions
image: alpine:3.21                      # Required: OCI image reference (pin a version tag)
digest: sha256:...                      # Optional: sha256:<64 lowercase hex chars> for pinning

entrypoints:                            # Required: non-empty list of allowed non-shell binaries
  - my-cli
  - helper-bin

permissions:                            # Secure-by-default: omitted fields deny access
  network: none                         # "none" (default) | "allowlist" | "full"
  allowed_domains: []                   # Required iff network == "allowlist" (e.g. api.github.com, *.example.com)
  workspace: none                       # "none" (default) | "ro" | "rw"
  secrets: []                           # Uppercase env var whitelist (^[A-Z_][A-Z0-9_]{0,127}$)
  memory_mb: 512                        # Default: 512, hard cap: 16384 (MemorySwap locked equal to Memory)
  cpus: 1.0                             # Default: 1.0, hard cap: 16.0
  tmpfs_mb: 64                          # Optional: /tmp tmpfs size (MB), default: 64, hard cap: 4096
  shm_mb: 64                            # Optional: /dev/shm size (MB), default: 64, hard cap: 2048
  pids_limit: 256                       # Optional: container PIDs limit, default: 256, hard cap: 2048
  timeout_sec: 300                      # Optional: default exec timeout (sec), default: 300, hard cap: 3600
```

### Validation & Security Invariants

- **No raw shell entrypoints**: `skrun` statically rejects `sh`, `bash`, `ash`, `dash`, `zsh`, `ksh`, `cmd`, `powershell`, and `pwsh` (including path-prefixed or `.exe` variants) in `entrypoints` to prevent shell injection.
- **Raw `argv` execution**: Every invocation runs `ContainerExec` with `[entrypoint, args...]` directly — no `sh -c` interpolation.
- **Workspace boundary**: When `workspace` is `ro` or `rw`, the host workspace is bind-mounted at `/workspace` (also set as container `WorkingDir`), so relative paths like `docs/spec.docx` resolve naturally. Host absolute paths pointing outside the authorized workspace are rejected.
- **Timeout eviction**: If an execution times out or is cancelled, `skrun` immediately evicts and destroys the warm-pool container so orphaned child processes (e.g., Chromium/FFmpeg) cannot leak into subsequent calls.

---

## 3. OCI Image & Sandbox Compatibility

Every container launched by `skrun` runs under strict hardening:
- `CapDrop: ["ALL"]`
- `Privileged: false`
- `SecurityOpt: ["no-new-privileges:true"]`
- `ReadonlyRootfs: true` with `/tmp` mounted as `tmpfs` (`rw,noexec,nosuid,size=<tmpfs_mb>m`)
- `ShmSize: <shm_mb>m` and `PidsLimit: <pids_limit>`
- Host workspace (when `workspace: ro` or `rw`) bind-mounted at `/workspace` (falls back to `/tmp` when `workspace: none`).

### Image Checklist

1. **Shell, `sleep`, and declared `entrypoints` present**: Warm-pool containers override `Entrypoint` with `/bin/sh -c "trap 'exit 0' TERM INT; while :; do sleep 3600; done"`. Choose Alpine or Debian-based images that include `/bin/sh`, `sleep`, and every binary listed in `entrypoints`; avoid `scratch` or distroless images.
2. **Read-only root filesystem**: Tools must not write caches or temporary files outside `/tmp` or `/workspace` (when `rw`). If a tool writes to `$HOME`, point `HOME` / cache env vars to `/tmp` or a workspace subdir inside your custom `Dockerfile`.
3. **Heavy runtimes (Chromium / FFmpeg / compilers)**: Increase `memory_mb`, `tmpfs_mb`, `shm_mb`, `pids_limit`, and `timeout_sec` explicitly in `permissions` (within ADR-0018 caps), and ensure Chromium launches with `--no-sandbox --disable-dev-shm-usage` inside containers.
4. **Missing output parent directories**: CLI tools like `ffmpeg` and `pandoc` do not automatically create missing subdirectories (e.g. `out/`). Document this clearly in `SKILL.md` so the Agent creates or chooses an existing output directory.
5. **Pin versions**: Prefer explicit tags (`pandoc/core:3-alpine`, `zricethezav/gitleaks:v8.21.2`) and optionally `digest: sha256:...`.

---

## 4. Writing High-Signal `SKILL.md` & `references/` Workflows

`SKILL.md` and optional `references/` + `assets/` are synced directly to `~/.agents/skills/<name>/` and `SKILL.md` is exposed via MCP `resources/read` (`skill://<name>/SKILL.md`) and `prompts/get` (`<name>`). Keep `SKILL.md` concise and move bulky deep-dive guides into `references/*.md` for progressive disclosure:

```markdown
---
name: my-skill
description: Use when <clear trigger condition> without installing <tool> locally.
---

# My Skill Workflow

## Execution
- **CLI**: `skrun exec my-skill -- my-cli [args...]`
- **MCP Gateway**: call `my-skill__exec` with `{"entrypoint": "my-cli", "args": [...]}`

## Operating Procedure
1. **Inspect before mutating**: Run `skrun exec my-skill -- my-cli inspect input.yaml` first so you do not guess structure.
2. **Use workspace-relative paths**: Pass clean relative paths (e.g. `docs/input.md`). Never base64-encode files.
3. **Respect sandbox constraints**: Mention offline (`network: none`), read-only (`workspace: ro`), or required secret setup (`skrun secret set <KEY> --skill <name>`) when relevant.
```

Tips:
- When migrating an upstream community `SKILL.md` that defines a command variable like `OM="<skill-dir>/bin/om"`, simply change that single line to `OM="skrun exec <skill-name> -- om"` — no host shim script is needed and all downstream command examples continue to work inside the container.
- Document non-obvious runtime limitations (for example, `pandoc/core` lacking LaTeX for `.pdf` output, or tools needing pre-existing output directories).

---

## 5. Security & Secret Isolation Guidelines

1. **Network**: Default to `network: none`. Only use `network: allowlist` with the minimal list of domains required (e.g. `api.github.com`). Avoid `network: full` unless strictly unavoidable.
2. **Workspace**: Use `none` for pure API skills, `ro` for read/query/audit skills (`data-query`, `secret-scan`), and `rw` only when the skill must write files (`media-kit`, `doc-convert`).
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

# 1. Validate skill.yaml, security invariants, and SKILL.md + references/ sync
skrun install -y --tap .\skills my-skill
skrun list

# 2. Verify allowed entrypoints and execution
skrun exec my-skill
skrun exec my-skill -- my-cli --version

# 3. Verify disallowed entrypoints are blocked and audited
skrun exec my-skill -- sh -c id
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

skrun install -y --tap ./skills my-skill
skrun list
skrun exec my-skill
skrun exec my-skill -- my-cli --version
skrun audit --skill my-skill --limit 5
skrun remove my-skill
```

### Verifying MCP Gateway Exposure (`skrun serve`)

With your skill installed in the isolated `SKRUN_HOME`, start `skrun serve` (stdio or `--transport http`) and verify:
- `tools/list` exposes `<skill>__exec` with `entrypoint` enum matching `skill.yaml` (with zero container cold start).
- `resources/list` includes `skill://<skill>/SKILL.md` and `resources/read` returns your workflow content.
- `prompts/list` includes `<skill>`.

---

## 7. Hosting Your Own Community or Team Git Tap

Any Git repository following the `skills/<skill-name>/{skill.yaml,SKILL.md,references/,assets/}` layout works as a `skrun` Git Tap:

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
