---
name: doc-convert
description: Use when converting local documents between Markdown, DOCX, HTML, RST, EPUB, and plain text offline using Pandoc without local installation.
---

# Document Conversion Workflow

## Operating Procedure
1. **Pick the lightest tool for the goal**:
   - If you only need to read or summarize the contents of a `.docx`, `.epub`, or `.html` file, call `doc-convert__extract_text` first instead of creating temporary files.
   - When turning rich documents into clean Markdown for editing or version control, prefer `doc-convert__to_markdown` (uses GitHub-Flavored Markdown with `--wrap=none`).
   - For general extension-based conversion (e.g., Markdown → DOCX, RST → EPUB), use `doc-convert__convert`.
2. **PDF caveat**: `pandoc/core` does not bundle a LaTeX engine (`pdflatex`/`xelatex`), so do not target `.pdf` output directly with `doc-convert__convert`; convert to `.html` or `.docx` instead and inform the user.
3. **Offline sandbox & output directories**: This skill runs with `network: none`, so remote images or URLs referenced inside HTML/Markdown documents will not be fetched during conversion. Ensure any target output subdirectory (such as `out/`) already exists before invoking Pandoc, as Pandoc does not create missing parent directories automatically.
