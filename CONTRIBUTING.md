# Contributing to `skrun-skills`

Thank you for helping grow the containerized Agent Skill ecosystem for `skrun`!

For the full `skill.yaml` schema reference, OCI image checklist, `SKILL.md` / `references/` authoring tips, and isolated local testing workflow with `skrun`, read [`docs/skill-developer-guide.md`](./docs/skill-developer-guide.md).

## Directory Layout

Place every skill in its own directory under `skills/<skill-name>/`:

```text
skills/
└── <skill-name>/
    ├── skill.yaml     # Required: declarative OCI image, entrypoints & sandbox permissions
    ├── SKILL.md       # Required: Agent workflow instructions (YAML frontmatter + Markdown)
    ├── references/    # Optional: static reference docs synced alongside SKILL.md
    ├── assets/        # Optional: static non-executable assets synced alongside SKILL.md
    └── Dockerfile     # Optional: only when publishing a custom OCI image (never synced to clients)
```

Rules:
- `<skill-name>` must match `^[a-z0-9][a-z0-9_-]{0,63}$`, must NOT contain `__` (reserved for MCP `<skill>__exec` namespacing), and must equal `name:` inside `skill.yaml`.
- Every skill MUST include a non-empty `SKILL.md` with YAML frontmatter (`name` and `description`).
- Never place symlinks or host executable scripts inside `references/` or `assets/`; `skrun` strips executable bits (`0o644`) and rejects symlinks.

---

## Security & Runtime Baselines

1. **Least Privilege by Default**
   - Prefer `network: none`. If outbound access is required, use `network: allowlist` with the smallest necessary `allowed_domains` list instead of `network: full`.
   - Use `workspace: none` when no local files are needed, `workspace: ro` for inspection/analysis tools, and `workspace: rw` only when the skill must write output files.
   - Declare only the exact environment variable keys needed in `permissions.secrets`. Never embed secrets in `skill.yaml`, `SKILL.md`, or Docker images.
   - Keep resource quotas minimal by default; only request larger `memory_mb`, `tmpfs_mb`, `shm_mb`, `pids_limit`, or `timeout_sec` when genuinely required by heavy runtimes (such as Chromium or video rendering).
2. **Entrypoint & Container Runtime Compatibility**
   - Declare only the specific non-shell binary names needed in `entrypoints` (raw shells like `sh`, `bash`, `ash`, `dash`, `zsh`, `cmd`, `powershell`, `pwsh` are strictly forbidden).
   - `skrun` runs warm-pool containers with `/bin/sh -c` keep-alive and a **read-only root filesystem** (with writable `/tmp` tmpfs). Ensure the chosen OCI image contains `/bin/sh`, `sleep`, and every binary listed in `entrypoints` (Alpine or Debian-based images; avoid `scratch`/distroless).
   - Use versioned image tags (or `digest: sha256:...`) whenever available.
3. **File Path Safety**
   - Instruct Agents to pass clean workspace-relative paths (the container working directory is `/workspace`).
   - Never ask the Agent to pass base64-encoded binary blobs over MCP tool arguments.

---

## Local Validation Before Opening a PR

From a machine with `skrun` installed, validate installation and execution against your local skill directory:

```bash
# Install directly from your local working tree (validates skill.yaml + SKILL.md + references/assets sync)
skrun install -y --tap ./skills <skill-name>

# Inspect registered skill metadata, permissions, and allowed entrypoints
skrun list
skrun exec <skill-name>

# Test real sandboxed execution
skrun exec <skill-name> -- <entrypoint> [args...]
```
