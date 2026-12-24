---
name: secret-scan
description: Use when auditing a project workspace or specific directory/file for hardcoded secrets, API tokens, or private keys before committing or publishing code.
---

# Secret Scan Workflow

## Execution
- **CLI**: `skrun exec secret-scan -- gitleaks [args...]`
- **MCP Gateway**: call `secret-scan__exec` with `{"entrypoint": "gitleaks", "args": [...]}`

This skill runs offline (`network: none`) with a read-only workspace (`workspace: ro`) mounted at `/workspace`.

## Common Commands
- **Scan the entire workspace (redacted JSON report on stdout)**:
  ```sh
  skrun exec secret-scan -- gitleaks detect --source /workspace --no-git --no-banner --redact --exit-code 0 --report-format json --report-path /dev/stdout
  ```
- **Scan a specific subdirectory or file**:
  ```sh
  skrun exec secret-scan -- gitleaks detect --source src/ --no-git --no-banner --redact --exit-code 0 --report-format json --report-path /dev/stdout
  ```

## Operating Procedure
1. **Choose the right scope**: Scan `/workspace` for a pre-commit or full-repository audit, or pass a specific relative file/directory (e.g. `src/` or `config/prod.yaml`) for faster, lower-noise checks.
2. **Always include `--redact`**: Keep `--redact --no-banner --exit-code 0 --report-format json --report-path /dev/stdout` so raw secret material is stripped before leaving the container and structured JSON is returned cleanly.
3. **Interpret JSON findings**:
   - An empty JSON array (`[]`) means no potential secrets were detected.
   - A non-empty JSON array lists findings with `RuleID`, `File`, `StartLine`, and redacted `Match`/`Secret` fields.
4. **Never expose raw secrets**: Summarize findings by file path, line number, and rule ID, and recommend moving real credentials into `skrun secret set <KEY> --skill <name>` and rotating any leaked tokens immediately.
