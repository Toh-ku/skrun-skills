---
name: github-mcp
description: Use when reading or managing GitHub issues, pull requests, repositories, or workflows through the sandboxed official GitHub MCP server.
---

# GitHub MCP Workflow

## Prerequisites
- Before using this skill, store your token in `skrun`'s encrypted secret vault scoped to `github-mcp`:
  ```bash
  skrun secret set GITHUB_PERSONAL_ACCESS_TOKEN --skill github-mcp
  ```
  (Or, if you stored it as a global secret via `skrun secret set GITHUB_PERSONAL_ACCESS_TOKEN`, explicitly grant access with `skrun secret grant GITHUB_PERSONAL_ACCESS_TOKEN --skill github-mcp`.)
- Never ask the user to paste their token into `skill.yaml` or client JSON configuration files.

## Operating Procedure
1. **Least-privilege sandbox**: This container has `workspace: none` (zero access to local host files) and `network: allowlist` (outbound HTTPS restricted exclusively to `api.github.com` and `uploads.github.com`).
2. **Read before mutating**: Inspect repository, issue, or PR state before creating comments, reviews, or pull requests.
3. **Confirm destructive or public actions**: Always confirm with the user before merging PRs, closing issues, creating releases, or pushing changes to remote branches.
