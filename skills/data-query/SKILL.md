---
name: data-query
description: Use when querying, filtering, or converting structured local files (YAML, JSON, TOML, XML, CSV) in read-only mode without loading huge files directly into context.
---

# Data Query Workflow

## Execution
- **CLI**: `skrun exec data-query -- yq [args...]`
- **MCP Gateway**: call `data-query__exec` with `{"entrypoint": "yq", "args": [...]}`

This skill runs offline (`network: none`) with a read-only workspace (`workspace: ro`) mounted at `/workspace`.

## Common Commands
- **List top-level keys before writing targeted queries**:
  ```sh
  skrun exec data-query -- yq eval keys config/app.yaml
  ```
- **Evaluate a targeted yq/jq-style expression**:
  ```sh
  skrun exec data-query -- yq eval ".services | keys" docker-compose.yaml
  ```
- **Convert YAML/TOML/XML/CSV to formatted JSON on stdout**:
  ```sh
  skrun exec data-query -- yq eval -o=json . config/app.yaml
  ```
- **Convert JSON/TOML/XML/CSV to formatted YAML on stdout**:
  ```sh
  skrun exec data-query -- yq eval -o=yaml . package.json
  ```

## Operating Procedure
1. **Inspect structure first**: For unfamiliar or large config/data files, inspect top-level `keys` before running complex filters so you do not guess field names.
2. **Filter inside the container**: Use targeted `yq eval` expressions (e.g. `.metadata.name`, `.items | length`, `.users[] | select(.active == true)`) to return only the relevant slice instead of dumping multi-megabyte files into context.
3. **Read-only guarantee**: Never pass in-place edit flags (`-i`); all output is printed to stdout and workspace files cannot be modified.
