---
name: data-query
description: Use when querying, filtering, or converting structured local files (YAML, JSON, TOML, XML, CSV) in read-only mode without loading huge files directly into context.
---

# Data Query Workflow

## Operating Procedure
1. **Inspect structure first**: For unfamiliar or large config/data files, call `data-query__list_keys` before running complex filters so you do not guess field names.
2. **Filter inside the container**: Use `data-query__query` with targeted `yq` expressions (e.g. `.metadata.name`, `.items | length`, `.users[] | select(.active == true)`) to return only the relevant slice instead of dumping multi-megabyte files.
3. **Read-only guarantee**: This skill mounts the workspace read-only (`workspace: ro`) and disables networking (`network: none`). Format conversion tools (`to_json`, `to_yaml`) print to stdout and never modify workspace files.
