#!/usr/bin/env python3
"""Validate all skill packages under skills/ in skrun-skills.

Mirrors the structural and security invariants enforced by Toh-ku/skrun
(ADR-0015..0018: internal/spec + internal/registry) plus repository conventions
documented in CONTRIBUTING.md and docs/skill-developer-guide.md.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

IDENT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SECRET_KEY_RE = re.compile(r"^[A-Z_][A-Z0-9_]{0,127}$")
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
DOMAIN_RE = re.compile(
    r"^(\*\.)?[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)
README_SKILL_LINK_RE = re.compile(r"\(\./skills/([^/)\s#]+)(?:/[^)\s]*)?\)")

TOP_LEVEL_KEYS = {
    "name",
    "version",
    "description",
    "image",
    "digest",
    "entrypoints",
    "permissions",
}
PERMISSION_KEYS = {
    "network",
    "allowed_domains",
    "workspace",
    "secrets",
    "memory_mb",
    "cpus",
    "tmpfs_mb",
    "shm_mb",
    "pids_limit",
    "timeout_sec",
}

VALID_NETWORKS = {"none", "allowlist", "full"}
VALID_WORKSPACES = {"none", "ro", "rw"}
ALLOWED_DOC_DIRS = ("references", "assets")

MAX_MEMORY_MB = 16384
MAX_CPUS = 16.0
MAX_TMPFS_MB = 4096
MAX_SHM_MB = 2048
MAX_PIDS_LIMIT = 2048
MAX_TIMEOUT_SEC = 3600

FORBIDDEN_SHELL_ENTRYPOINTS = {
    "sh",
    "bash",
    "ash",
    "dash",
    "zsh",
    "ksh",
    "cmd",
    "powershell",
    "pwsh",
}


def is_int_strict(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def is_number_strict(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def validate_identifier(label: str, val: Any) -> str | None:
    if not isinstance(val, str) or not val.strip():
        return f"{label} is required and must be a non-empty string"
    if "__" in val:
        return (
            f"{label} {val!r} must not contain double underscores "
            '("__" is reserved for MCP namespacing)'
        )
    if not IDENT_RE.match(val):
        return f"invalid {label} {val!r}: must match {IDENT_RE.pattern}"
    return None


def is_forbidden_shell_entrypoint(ep: str) -> bool:
    base = ep.replace("\\", "/").rsplit("/", 1)[-1].lower()
    if base.endswith(".exe"):
        base = base[:-4]
    return base in FORBIDDEN_SHELL_ENTRYPOINTS


def validate_entrypoints(dir_name: str, entrypoints: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(entrypoints, list) or len(entrypoints) == 0:
        return [f"{dir_name}: skill.yaml must declare a non-empty 'entrypoints' list"]

    seen: set[str] = set()
    for idx, ep in enumerate(entrypoints):
        if not isinstance(ep, str) or not ep.strip():
            errs.append(f"{dir_name}: entrypoints[{idx}] must be a non-empty string")
            continue
        if any(ch in ep for ch in (" ", "\t", "\r", "\n", "\x00", "\\")):
            errs.append(
                f"{dir_name}: invalid entrypoint {ep!r}: must not contain whitespace, backslashes, or NUL bytes"
            )
            continue
        if ".." in ep:
            errs.append(
                f"{dir_name}: invalid entrypoint {ep!r}: path traversal ('..') is forbidden"
            )
            continue
        if is_forbidden_shell_entrypoint(ep):
            errs.append(
                f"{dir_name}: entrypoint {ep!r} is forbidden: raw shell binaries cannot be declared as skill entrypoints"
            )
            continue
        if ep in seen:
            errs.append(f"{dir_name}: duplicate entrypoint {ep!r}")
            continue
        seen.add(ep)
    return errs


def validate_skill_md(skill_dir: Path, expected_name: str) -> list[str]:
    errs: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if skill_md.is_symlink():
        return [f"{skill_dir.name}: SKILL.md must not be a symlink"]
    if not skill_md.is_file():
        return [f"{skill_dir.name}: missing required SKILL.md"]

    content = skill_md.read_text(encoding="utf-8")
    if not content.strip():
        return [f"{skill_dir.name}: SKILL.md must not be empty"]

    normalized = content.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return [f"{skill_dir.name}: SKILL.md must begin with YAML frontmatter ('---')"]

    end_idx = normalized.find("\n---", 3)
    if end_idx == -1:
        return [f"{skill_dir.name}: SKILL.md YAML frontmatter is missing closing '---'"]

    after_fence = normalized[end_idx + 4 :]
    if after_fence and not after_fence.startswith("\n"):
        return [f"{skill_dir.name}: SKILL.md closing '---' must be on its own line"]

    fm_raw = normalized[4:end_idx]
    body = after_fence.lstrip("\n")

    try:
        fm = yaml.safe_load(fm_raw)
    except yaml.YAMLError as exc:
        return [f"{skill_dir.name}: invalid YAML in SKILL.md frontmatter: {exc}"]

    if not isinstance(fm, dict):
        errs.append(f"{skill_dir.name}: SKILL.md frontmatter must be a YAML mapping")
    else:
        fm_name = fm.get("name")
        if fm_name != expected_name:
            errs.append(
                f"{skill_dir.name}: SKILL.md frontmatter name {fm_name!r} "
                f"must match skill name {expected_name!r}"
            )
        fm_desc = fm.get("description")
        if not isinstance(fm_desc, str) or not fm_desc.strip():
            errs.append(
                f"{skill_dir.name}: SKILL.md frontmatter must include a non-empty description"
            )

    if not body.strip():
        errs.append(f"{skill_dir.name}: SKILL.md body after frontmatter must not be empty")

    return errs


def validate_doc_assets(skill_dir: Path) -> tuple[list[str], int]:
    """Validate optional references/ and assets/ directories per ADR-0017."""
    errs: list[str] = []
    doc_count = 0
    for root_name in ALLOWED_DOC_DIRS:
        sub = skill_dir / root_name
        if sub.is_symlink():
            errs.append(f"{skill_dir.name}: {root_name}/ must not be a symlink")
            continue
        if not sub.exists():
            continue
        if not sub.is_dir():
            errs.append(f"{skill_dir.name}: {root_name} must be a directory")
            continue
        for entry in sorted(sub.rglob("*")):
            rel = entry.relative_to(skill_dir).as_posix()
            if entry.is_symlink():
                errs.append(
                    f"{skill_dir.name}: symlinks are not allowed in doc assets: {rel}"
                )
            elif entry.is_file():
                doc_count += 1
            elif not entry.is_dir():
                errs.append(
                    f"{skill_dir.name}: non-regular file not allowed in doc assets: {rel}"
                )
    return errs, doc_count


def validate_skill_dir(skill_dir: Path) -> tuple[list[str], list[str], dict[str, Any] | None]:
    errors: list[str] = []
    warnings: list[str] = []
    dir_name = skill_dir.name

    if err := validate_identifier("skill directory name", dir_name):
        errors.append(f"{dir_name}: {err}")

    manifest_path = skill_dir / "skill.yaml"
    if manifest_path.is_symlink():
        errors.append(f"{dir_name}: skill.yaml must not be a symlink")
        return errors, warnings, None
    if not manifest_path.is_file():
        errors.append(f"{dir_name}: missing required skill.yaml")
        return errors, warnings, None

    raw_text = manifest_path.read_text(encoding="utf-8")
    if not raw_text.strip():
        errors.append(f"{dir_name}: skill.yaml is empty")
        return errors, warnings, None

    try:
        docs = list(yaml.safe_load_all(raw_text))
    except yaml.YAMLError as exc:
        errors.append(f"{dir_name}: failed to parse skill.yaml: {exc}")
        return errors, warnings, None

    if len(docs) != 1 or not isinstance(docs[0], dict):
        errors.append(
            f"{dir_name}: skill.yaml must contain exactly one YAML mapping document"
        )
        return errors, warnings, None

    spec = docs[0]
    unknown_top = sorted(set(spec.keys()) - TOP_LEVEL_KEYS)
    if unknown_top:
        errors.append(f"{dir_name}: unknown top-level field(s) in skill.yaml: {unknown_top}")

    name = spec.get("name")
    if err := validate_identifier("skill name", name):
        errors.append(f"{dir_name}: {err}")
    elif name != dir_name:
        errors.append(
            f"{dir_name}: skill.yaml name {name!r} must match directory name {dir_name!r}"
        )

    version = spec.get("version")
    if not isinstance(version, str) or not version.strip():
        errors.append(f"{dir_name}: skill.yaml must declare a non-empty string 'version'")

    description = spec.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append(f"{dir_name}: skill.yaml must declare a non-empty 'description'")

    image = spec.get("image")
    if not isinstance(image, str) or not image.strip():
        errors.append(f"{dir_name}: skill.yaml image is required")
    elif any(ch in image for ch in (" ", "\t", "\r", "\n")):
        errors.append(f"{dir_name}: skill.yaml image must not contain whitespace: {image!r}")
    elif image.endswith(":latest") and not spec.get("digest"):
        warnings.append(
            f"{dir_name}: image {image!r} uses ':latest' without a pinned digest"
        )

    digest = spec.get("digest")
    if digest is not None:
        if not isinstance(digest, str) or not DIGEST_RE.match(digest):
            errors.append(
                f"{dir_name}: invalid digest {digest!r}: expected sha256:<64 lowercase hex chars>"
            )

    entrypoints = spec.get("entrypoints")
    errors.extend(validate_entrypoints(dir_name, entrypoints))

    perms = spec.get("permissions")
    if perms is None:
        perms = {}
    if not isinstance(perms, dict):
        errors.append(f"{dir_name}: permissions must be a YAML mapping")
        perms = {}
    else:
        unknown_perms = sorted(set(perms.keys()) - PERMISSION_KEYS)
        if unknown_perms:
            errors.append(f"{dir_name}: unknown permissions field(s): {unknown_perms}")

    network = perms.get("network", "none")
    if not isinstance(network, str) or network not in VALID_NETWORKS:
        errors.append(f"{dir_name}: invalid permissions.network {network!r}")
        network = "none"
    elif network == "full":
        warnings.append(
            f"{dir_name}: uses permissions.network='full'; prefer 'none' or 'allowlist' if possible"
        )

    allowed_domains = perms.get("allowed_domains")
    if network == "allowlist":
        if not isinstance(allowed_domains, list) or len(allowed_domains) == 0:
            errors.append(
                f"{dir_name}: permissions.allowed_domains must be a non-empty list when network is 'allowlist'"
            )
        else:
            for domain in allowed_domains:
                if not isinstance(domain, str) or not DOMAIN_RE.match(domain):
                    errors.append(f"{dir_name}: invalid allowed domain {domain!r}")
    elif allowed_domains:
        errors.append(
            f"{dir_name}: permissions.allowed_domains is only valid when network is 'allowlist'"
        )

    workspace = perms.get("workspace", "none")
    if not isinstance(workspace, str) or workspace not in VALID_WORKSPACES:
        errors.append(f"{dir_name}: invalid permissions.workspace {workspace!r}")
        workspace = "none"

    secrets = perms.get("secrets") or []
    if not isinstance(secrets, list):
        errors.append(f"{dir_name}: permissions.secrets must be a list of env var names")
        secrets = []
    else:
        seen_secrets: set[str] = set()
        for key in secrets:
            if not isinstance(key, str) or not SECRET_KEY_RE.match(key):
                errors.append(
                    f"{dir_name}: invalid secret name {key!r}: must match {SECRET_KEY_RE.pattern}"
                )
            elif key in seen_secrets:
                errors.append(f"{dir_name}: duplicate secret name {key!r}")
            else:
                seen_secrets.add(key)

    int_limits = (
        ("memory_mb", MAX_MEMORY_MB),
        ("tmpfs_mb", MAX_TMPFS_MB),
        ("shm_mb", MAX_SHM_MB),
        ("pids_limit", MAX_PIDS_LIMIT),
        ("timeout_sec", MAX_TIMEOUT_SEC),
    )
    for field, cap in int_limits:
        if field in perms and perms[field] is not None:
            val = perms[field]
            if not is_int_strict(val) or val <= 0 or val > cap:
                errors.append(
                    f"{dir_name}: permissions.{field} must be an integer between 1 and {cap}, got {val!r}"
                )

    if "cpus" in perms and perms["cpus"] is not None:
        val = perms["cpus"]
        if not is_number_strict(val) or val <= 0 or val > MAX_CPUS:
            errors.append(
                f"{dir_name}: permissions.cpus must be between 0 and {MAX_CPUS:g}, got {val!r}"
            )

    errors.extend(validate_skill_md(skill_dir, name if isinstance(name, str) else dir_name))
    doc_errs, doc_count = validate_doc_assets(skill_dir)
    errors.extend(doc_errs)

    ep_display = (
        ", ".join(str(e) for e in entrypoints)
        if isinstance(entrypoints, list) and entrypoints
        else "—"
    )
    summary = {
        "name": dir_name,
        "version": str(version or ""),
        "entrypoints": ep_display,
        "network": network,
        "workspace": workspace,
        "secrets": ", ".join(secrets) if secrets else "—",
        "image": str(image or ""),
        "docs": f"SKILL.md + {doc_count}" if doc_count > 0 else "SKILL.md",
    }
    return errors, warnings, summary


def check_readme_links(repo_root: Path, skill_names: set[str]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    readme = repo_root / "README.md"
    if not readme.is_file():
        return errors, warnings

    text = readme.read_text(encoding="utf-8")
    linked = set(README_SKILL_LINK_RE.findall(text))
    for target in sorted(linked - skill_names):
        errors.append(
            f"README.md references './skills/{target}', which does not exist under skills/"
        )
    for missing in sorted(skill_names - linked):
        warnings.append(
            f"skill {missing!r} is not listed in README.md's Available Skills table"
        )
    return errors, warnings


def write_step_summary(summaries: list[dict[str, Any]], warnings: list[str], errors: list[str]) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    lines = [
        "## Skills Validation Summary",
        "",
        "| Skill | Version | Entrypoints | Network | Workspace | Secrets | Image | Docs |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for item in summaries:
        lines.append(
            f"| `{item['name']}` | `{item['version']}` | `{item['entrypoints']}` | "
            f"`{item['network']}` | `{item['workspace']}` | `{item['secrets']}` | "
            f"`{item['image']}` | {item['docs']} |"
        )
    if warnings:
        lines.extend(["", "### Warnings", ""])
        for w in warnings:
            lines.append(f"- {w}")
    if errors:
        lines.extend(["", "### Errors", ""])
        for e in errors:
            lines.append(f"- {e}")
    lines.append("")
    with open(summary_path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    skills_root = repo_root / "skills"
    if not skills_root.is_dir():
        print("ERROR: skills/ directory not found", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    all_warnings: list[str] = []
    summaries: list[dict[str, Any]] = []
    skill_dirs: list[Path] = []

    for entry in sorted(skills_root.iterdir()):
        if entry.name.startswith("."):
            continue
        if not entry.is_dir():
            all_errors.append(
                f"skills/{entry.name}: unexpected non-directory file directly under skills/"
            )
            continue
        skill_dirs.append(entry)

    if not skill_dirs:
        all_errors.append("skills/: repository must contain at least one skill directory")

    for skill_dir in skill_dirs:
        errs, warns, summary = validate_skill_dir(skill_dir)
        all_errors.extend(errs)
        all_warnings.extend(warns)
        if summary:
            summaries.append(summary)

    readme_errs, readme_warns = check_readme_links(
        repo_root, {d.name for d in skill_dirs}
    )
    all_errors.extend(readme_errs)
    all_warnings.extend(readme_warns)

    for warn in all_warnings:
        print(f"::warning::{warn}")
    for err in all_errors:
        print(f"::error::{err}", file=sys.stderr)

    write_step_summary(summaries, all_warnings, all_errors)

    if all_errors:
        print(
            f"\nValidation failed with {len(all_errors)} error(s) across {len(skill_dirs)} skill(s).",
            file=sys.stderr,
        )
        return 1

    print(
        f"Validated {len(skill_dirs)} skill(s) successfully ({len(all_warnings)} warning(s))."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
