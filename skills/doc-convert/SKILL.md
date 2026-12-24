---
name: doc-convert
description: Use when converting local documents between Markdown, DOCX, HTML, RST, EPUB, and plain text offline using Pandoc without local installation.
---

# Document Conversion Workflow

## Execution
- **CLI**: `skrun exec doc-convert -- pandoc [args...]`
- **MCP Gateway**: call `doc-convert__exec` with `{"entrypoint": "pandoc", "args": [...]}`

All commands run offline (`network: none`) with container working directory `/workspace`. Pass clean workspace-relative paths.

## Common Commands
- **Extract plain text to stdout** (lightest option when you only need to read/summarize):
  ```sh
  skrun exec doc-convert -- pandoc docs/spec.docx -t plain --wrap=none
  ```
- **Convert DOCX/HTML/RST/EPUB to GitHub-Flavored Markdown**:
  ```sh
  skrun exec doc-convert -- pandoc docs/report.docx -t gfm --wrap=none -o out/report.md
  ```
- **Render standalone HTML with title**:
  ```sh
  skrun exec doc-convert -- pandoc docs/report.md --standalone --metadata title=Report -o out/report.html
  ```
- **General format conversion** (format inferred from file extensions):
  ```sh
  skrun exec doc-convert -- pandoc docs/spec.md -o out/spec.docx
  ```

## Operating Procedure
1. **Pick the lightest output for the goal**: Extract plain text to stdout when only reading or summarizing; use `-t gfm --wrap=none` when producing Markdown for editing or version control.
2. **PDF caveat**: `pandoc/core` does not bundle a LaTeX engine (`pdflatex`/`xelatex`), so do not target `.pdf` output directly; convert to `.html` or `.docx` instead and inform the user.
3. **Offline sandbox & output directories**: Because `network: none` is enforced, remote images or URLs inside HTML/Markdown documents are not fetched during conversion. Ensure any target output subdirectory (such as `out/`) already exists before invoking Pandoc, as Pandoc does not create missing parent directories automatically.
