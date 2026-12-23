#!/usr/bin/env python3
"""Validate all skill packages under skills/ in skrun-skills.

Mirrors the structural and security invariants enforced by Toh-ku/skrun
(internal/spec + internal/registry) plus repository conventions documented in
CONTRIBUTING.md and docs/skill-developer-guide.md.
"""

from __future__ import annotations

import os
import posixpath
import re
import sys
from pathlib import Path
from typing import Any

import yaml

IDENT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
PARAM_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")
SECRET_KEY_RE = re.compile(r"^[A-Z_][A-Z0-9_]{0,127}$")
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
DOMAIN_RE = re.compile(
    r"^(\*\.)?[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)
TEMPLATE_ACTION_RE = re.compile(r"\{\{(.*?)\}\}")
TEMPLATE_PARAM_RE = re.compile(r"^\s*\.([a-zA-Z_][a-zA-Z0-9_]*)\s*$")
README_SKILL_LINK_RE = re.compile(r"\(\./skills/([^/)\s#]+)(?:/[^)\s]*)?\)")

TOP_LEVEL_KEYS = {
    "name",
    "version",
    "description",
    "image",
    "digest",
    "mode",
    "command",
    "permissions",
    "tools",
}
PERMISSION_KEYS = {
    "network",
    "allowed_domains",
    "workspace",
    "secrets",
    "memory_mb",
    "cpus",
}
TOOL_KEYS = {"name", "description", "inputs", "command"}
INPUT_KEYS = {"type", "description", "required", "default", "access"}

VALID_MODES = {"command", "mcp-stdio"}
VALID_NETWORKS = {"none", "allowlist", "full"}
VALID_WORKSPACES = {"none", "ro", "rw"}
VALID_INPUT_TYPES = {"string", "integer", "boolean", "file"}
SHELL_EXECUTABLES = {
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


def validate_relative_file_path(raw: str) -> str | None:
    if "\x00" in raw:
        return "file path must not contain NUL bytes"
    if "\r" in raw or "\n" in raw:
        return "file path must not contain newline characters"
    trimmed = raw.strip()
    if not trimmed:
        return "file path must not be empty"
    if trimmed.startswith("/") or trimmed.startswith("\\"):
        return f"absolute file paths are not allowed: {raw!r}"
    if len(trimmed) >= 2 and trimmed[0].isalpha() and trimmed[1] == ":":
        return f"drive-qualified file paths are not allowed: {raw!r}"
    cleaned = posixpath.normpath(trimmed.replace("\\", "/"))
    if cleaned in (".", "/", "..") or cleaned.startswith("../"):
        return f"file path escapes workspace boundary: {raw!r}"
    return None


def is_unsafe_shell_eval(cmd: list[str]) -> bool:
    if len(cmd) < 3:
        return False
    base = cmd[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if base.endswith(".exe"):
        base = base[:-4]
    if base not in SHELL_EXECUTABLES:
        return False
    for idx in range(1, len(cmd) - 1):
        flag = cmd[idx]
        if (
            flag in ("-c", "/c", "/C")
            or flag.lower() == "-command"
            or (flag.startswith("-") and not flag.startswith("--") and "c" in flag)
        ):
            if any("{{" in part for part in cmd[idx + 1 :]):
                return True
    return False


def validate_command_templates(
    tool_name: str, cmd: list[str], declared_inputs: set[str]
) -> list[str]:
    errs: list[str] = []
    for idx, arg in enumerate(cmd):
        if "\x00" in arg:
            errs.append(f"tool {tool_name!r}: argv[{idx}] must not contain NUL byte")
        open_count = arg.count("{{")
        close_count = arg.count("}}")
        if open_count != close_count:
            errs.append(
                f"tool {tool_name!r}: argv[{idx}] has unbalanced template braces: {arg!r}"
            )
            continue
        for match in TEMPLATE_ACTION_RE.finditer(arg):
            expr = match.group(1)
            param_match = TEMPLATE_PARAM_RE.match(expr)
            if not param_match:
                errs.append(
                    f"tool {tool_name!r}: argv[{idx}] uses unsupported template "
                    f"expression {{{{{expr}}}}} (expected {{{{.param}}}})"
                )
                continue
            param = param_match.group(1)
            if param not in declared_inputs:
                errs.append(
                    f"tool {tool_name!r}: argv[{idx}] references undeclared input "
                    f"{param!r}"
                )
    return errs


def validate_default_value(input_type: str, default: Any) -> str | None:
    if input_type == "string":
        if not isinstance(default, str):
            return f"expected string default, got {type(default).__name__}"
        if "\x00" in default:
            return "string default must not contain NUL bytes"
    elif input_type == "file":
        if not isinstance(default, str):
            return f"expected file path string default, got {type(default).__name__}"
        return validate_relative_file_path(default)
    elif input_type == "boolean":
        if not isinstance(default, bool):
            return f"expected boolean default, got {type(default).__name__}"
    elif input_type == "integer":
        if not is_int_strict(default):
            return f"expected integer default, got {type(default).__name__}"
    return None


def validate_skill_md(skill_dir: Path, expected_name: str) -> list[str]:
    errs: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{skill_dir.name}: missing required SKILL.md"]

    content = skill_md.read_text(encoding="utf-8")
    if not content.strip():
        return [f"{skill_dir.name}: SKILL.md must not be empty"]

    normalized = content.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return [f"{skill_dir.name}: SKILL.md must begin with YAML frontmatter ('---')"]

    end_idx = normalized.find("\n---", 4)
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


def validate_skill_dir(skill_dir: Path) -> tuple[list[str], list[str], dict[str, Any] | None]:
    errors: list[str] = []
    warnings: list[str] = []
    dir_name = skill_dir.name

    if err := validate_identifier("skill directory name", dir_name):
        errors.append(f"{dir_name}: {err}")

    manifest_path = skill_dir / "skill.yaml"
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
    else:
        if image.endswith(":latest") and not spec.get("digest"):
            warnings.append(
                f"{dir_name}: image {image!r} uses ':latest' without a pinned digest"
            )

    digest = spec.get("digest")
    if digest is not None:
        if not isinstance(digest, str) or not DIGEST_RE.match(digest):
            errors.append(
                f"{dir_name}: invalid digest {digest!r}: expected sha256:<64 lowercase hex chars>"
            )

    mode = spec.get("mode", "command")
    if not isinstance(mode, str) or mode not in VALID_MODES:
        errors.append(
            f"{dir_name}: invalid mode {mode!r} (expected 'command' or 'mcp-stdio')"
        )
        mode = "command"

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

    if "memory_mb" in perms and perms["memory_mb"] is not None:
        if not is_int_strict(perms["memory_mb"]) or perms["memory_mb"] <= 0:
            errors.append(
                f"{dir_name}: permissions.memory_mb must be a positive integer, got {perms['memory_mb']!r}"
            )

    if "cpus" in perms and perms["cpus"] is not None:
        if not is_number_strict(perms["cpus"]) or perms["cpus"] <= 0:
            errors.append(
                f"{dir_name}: permissions.cpus must be a positive number, got {perms['cpus']!r}"
            )

    top_cmd = spec.get("command")
    tools = spec.get("tools")

    if mode == "command":
        if top_cmd:
            errors.append(
                f"{dir_name}: top-level 'command' is only valid when mode is 'mcp-stdio'"
            )
        if not isinstance(tools, list) or len(tools) == 0:
            errors.append(f"{dir_name}: command-mode skill must declare at least one tool")
    elif mode == "mcp-stdio" and top_cmd is not None:
        if (
            not isinstance(top_cmd, list)
            or len(top_cmd) == 0
            or not all(isinstance(arg, str) for arg in top_cmd)
        ):
            errors.append(f"{dir_name}: top-level 'command' must be a non-empty list of strings")
        else:
            if not top_cmd[0].strip():
                errors.append(f"{dir_name}: top-level command argv[0] must not be empty")
            for idx, arg in enumerate(top_cmd):
                if "\x00" in arg:
                    errors.append(f"{dir_name}: top-level command argv[{idx}] contains NUL byte")
            if is_unsafe_shell_eval(top_cmd):
                errors.append(
                    f"{dir_name}: top-level command forbids interpolating templates into shell '-c'"
                )

    tool_count = 0
    if tools is not None:
        if not isinstance(tools, list):
            errors.append(f"{dir_name}: 'tools' must be a list")
        else:
            tool_count = len(tools)
            seen_tools: set[str] = set()
            for idx, tool in enumerate(tools):
                if not isinstance(tool, dict):
                    errors.append(f"{dir_name}: tools[{idx}] must be a YAML mapping")
                    continue
                unknown_tool = sorted(set(tool.keys()) - TOOL_KEYS)
                if unknown_tool:
                    errors.append(
                        f"{dir_name}: tools[{idx}] has unknown field(s): {unknown_tool}"
                    )
                t_name = tool.get("name")
                if err := validate_identifier("tool name", t_name):
                    errors.append(f"{dir_name}: tools[{idx}]: {err}")
                    continue
                if t_name in seen_tools:
                    errors.append(f"{dir_name}: duplicate tool name {t_name!r}")
                seen_tools.add(t_name)

                t_desc = tool.get("description")
                if not isinstance(t_desc, str) or not t_desc.strip():
                    errors.append(
                        f"{dir_name}: tool {t_name!r} must include a non-empty description"
                    )

                inputs = tool.get("inputs") or {}
                declared_inputs: set[str] = set()
                if not isinstance(inputs, dict):
                    errors.append(f"{dir_name}: tool {t_name!r}: inputs must be a mapping")
                else:
                    for p_name, p_spec in inputs.items():
                        if not isinstance(p_name, str) or not PARAM_NAME_RE.match(p_name):
                            errors.append(
                                f"{dir_name}: tool {t_name!r}: invalid input parameter name {p_name!r}"
                            )
                            continue
                        declared_inputs.add(p_name)
                        if not isinstance(p_spec, dict):
                            errors.append(
                                f"{dir_name}: tool {t_name!r}: input {p_name!r} must be a mapping"
                            )
                            continue
                        unknown_in = sorted(set(p_spec.keys()) - INPUT_KEYS)
                        if unknown_in:
                            errors.append(
                                f"{dir_name}: tool {t_name!r}: input {p_name!r} has unknown field(s): {unknown_in}"
                            )
                        p_type = p_spec.get("type")
                        if p_type not in VALID_INPUT_TYPES:
                            errors.append(
                                f"{dir_name}: tool {t_name!r}: input {p_name!r} has invalid type {p_type!r}"
                            )
                            continue
                        if "required" in p_spec and not isinstance(p_spec["required"], bool):
                            errors.append(
                                f"{dir_name}: tool {t_name!r}: input {p_name!r} 'required' must be boolean"
                            )
                        access = p_spec.get("access")
                        if p_type == "file":
                            eff_access = access if access is not None else "ro"
                            if eff_access not in ("ro", "rw"):
                                errors.append(
                                    f"{dir_name}: tool {t_name!r}: input {p_name!r} invalid file access {eff_access!r}"
                                )
                            if workspace == "none":
                                errors.append(
                                    f"{dir_name}: tool {t_name!r}: file input {p_name!r} requires workspace 'ro' or 'rw', but permissions.workspace is 'none'"
                                )
                            elif eff_access == "rw" and workspace == "ro":
                                errors.append(
                                    f"{dir_name}: tool {t_name!r}: file input {p_name!r} requests 'rw', exceeding permissions.workspace 'ro'"
                                )
                        elif access is not None:
                            errors.append(
                                f"{dir_name}: tool {t_name!r}: input {p_name!r} 'access' is only valid for type 'file'"
                            )

                        if "default" in p_spec and p_spec["default"] is not None:
                            if derr := validate_default_value(p_type, p_spec["default"]):
                                errors.append(
                                    f"{dir_name}: tool {t_name!r}: input {p_name!r} default: {derr}"
                                )

                if mode == "command":
                    t_cmd = tool.get("command")
                    if (
                        not isinstance(t_cmd, list)
                        or len(t_cmd) == 0
                        or not all(isinstance(arg, str) for arg in t_cmd)
                    ):
                        errors.append(
                            f"{dir_name}: tool {t_name!r}: command must be a non-empty list of strings"
                        )
                    else:
                        if not t_cmd[0].strip():
                            errors.append(
                                f"{dir_name}: tool {t_name!r}: command argv[0] must not be empty"
                            )
                        if is_unsafe_shell_eval(t_cmd):
                            errors.append(
                                f"{dir_name}: tool {t_name!r}: interpolating templates into shell '-c' is forbidden"
                            )
                        errors.extend(
                            validate_command_templates(t_name, t_cmd, declared_inputs)
                        )

    errors.extend(validate_skill_md(skill_dir, name if isinstance(name, str) else dir_name))

    summary = {
        "name": dir_name,
        "version": str(version or ""),
        "mode": mode,
        "network": network,
        "workspace": workspace,
        "secrets": ", ".join(secrets) if secrets else "—",
        "image": str(image or ""),
        "tools": str(tool_count) if mode == "command" else "dynamic (MCP)",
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
        "| Skill | Version | Mode | Network | Workspace | Secrets | Image | Tools |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for item in summaries:
        lines.append(
            f"| `{item['name']}` | `{item['version']}` | `{item['mode']}` | "
            f"`{item['network']}` | `{item['workspace']}` | `{item['secrets']}` | "
            f"`{item['image']}` | {item['tools']} |"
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
