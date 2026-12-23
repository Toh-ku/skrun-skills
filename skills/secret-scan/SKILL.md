---
name: secret-scan
description: Use when auditing a project workspace or specific directory/file for hardcoded secrets, API tokens, or private keys before committing or publishing code.
---

# Secret Scan Workflow

## Operating Procedure
1. **Choose the right scope**:
   - Call `secret-scan__scan_workspace` for a pre-commit or full-repository check.
   - Call `secret-scan__scan_path` when auditing a single file or subdirectory (faster and lower noise).
2. **Interpret JSON findings**:
   - Both tools run with `--exit-code 0` and `--report-format json` so structured output is always returned cleanly.
   - An empty JSON array (`[]`) means no potential secrets were detected.
   - A non-empty JSON array lists findings with `RuleID`, `File`, `StartLine`, and redacted `Match`/`Secret` fields.
3. **Never expose raw secrets**:
   - Gitleaks runs with `--redact` enabled so raw secret material is stripped before leaving the container.
   - Summarize findings by file path, line number, and rule ID, and recommend moving real credentials into `skrun secret set <KEY>` or environment variables and rotating any leaked tokens immediately.
