# Contributing to `skrun-skills`

Thank you for helping grow the containerized Agent Skill ecosystem for `skrun`!

For the full `skill.yaml` schema reference, OCI image checklist, `SKILL.md` authoring tips, and isolated local testing workflow with `skrun`, read [`docs/skill-developer-guide.md`](./docs/skill-developer-guide.md).

## Directory Layout

Place every skill in its own directory under `skills/<skill-name>/`:

```text
skills/
└── <skill-name>/
    ├── skill.yaml   # Required: declarative manifest & sandbox permissions
    ├── SKILL.md     # Required: Agent workflow instructions (YAML frontmatter + Markdown)
    └── Dockerfile   # Optional: only when publishing a custom OCI image
```

Rules:
- `<skill-name>` must match `^[a-z0-9][a-z0-9_-]{0,63}$`, must NOT contain `__` (reserved for MCP `<skill>__<tool>` namespacing), and must equal `name:` inside `skill.yaml`.
- Every skill MUST include a non-empty `SKILL.md` with YAML frontmatter (`name` and `description`).

---

## Security & Runtime Baselines

1. **Least Privilege by Default**
   - Prefer `network: none`. If outbound access is required, use `network: allowlist` with the smallest necessary `allowed_domains` list instead of `network: full`.
   - Use `workspace: none` when no local files are needed, `workspace: ro` for inspection/analysis tools, and `workspace: rw` only when the skill must write output files.
   - Declare only the exact environment variable keys needed in `permissions.secrets`. Never embed secrets in `skill.yaml`, `SKILL.md`, or Docker images.
2. **Command-Mode Runtime Compatibility**
   - `skrun` runs `mode: command` warm-pool containers with `/bin/sh -c` keep-alive and a **read-only root filesystem** (with writable `/tmp` tmpfs).
   - Ensure the chosen OCI image contains `/bin/sh` and `sleep` (Alpine or Debian-based images; avoid `scratch`/distroless for `mode: command`).
   - Always pass `command:` as a structured `argv` array. Never use `sh -c "...{{.input}}..."`.
   - Use versioned image tags (or `digest: sha256:...`) whenever available.
3. **File Path Safety**
   - Declare file parameters with `type: file` and explicit `access: ro` or `access: rw`, referenced inside commands as `/workspace/{{.param}}`.
   - Never ask the Agent to pass base64-encoded binary blobs over MCP tool arguments.

---

## Local Validation Before Opening a PR

From a machine with `skrun` installed, validate installation and execution against your local skill directory:

```bash
# Install directly from your local working tree (validates skill.yaml + SKILL.md)
skrun install ./skills/<skill-name>

# Inspect registered skill metadata and permissions
skrun list

# Test execution (for mode: command skills)
skrun run <skill-name> <tool-name> --input sample.txt
```
