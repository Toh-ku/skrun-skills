## 改动概述

<!-- 请简述本次 PR 新增或修改了什么 Skill / 文档 / CI，以及背后的动机 -->

## 关联 Issue

<!-- 如有关联 Issue，请使用 Closes #123 或 Refs #123 -->

- Issue: #

## 变更类型

- [ ] `feat(skills)`: 新增容器化 Skill
- [ ] `fix(skills)`: 修复已有 Skill（命令模板、镜像兼容、权限或 `SKILL.md` 问题）
- [ ] `chore(skills)`: 升级 OCI 镜像版本或补充 `digest` 锁定
- [ ] `docs`: 文档或 `SKILL.md` 工作流优化
- [ ] `ci` / `chore`: `.github` 工作流、校验脚本或仓库维护

## 涉及 Skill 与权限摘要

<!-- 新增或修改 Skill 时请填写以下摘要；纯文档/CI 变更可留空 -->

| 字段 | 说明 |
| :--- | :--- |
| Skill 名称 | `skills/<skill-name>` |
| 执行模式 (`mode`) | `command` / `mcp-stdio` |
| OCI 镜像 (`image` / `digest`) | `<image>:<tag>` |
| 网络权限 (`network` / `allowed_domains`) | `none` / `allowlist (...)` |
| 工作区权限 (`workspace`) | `none` / `ro` / `rw` |
| 密钥白名单 (`secrets`) | 无 / `ENV_KEY` |

## 本地验证

<!-- 请列出在隔离 SKRUN_HOME 下完成的本地验证命令与结果 -->

- [ ] `skrun install -y --tap ./skills <skill-name>`（校验 `skill.yaml` 与 `SKILL.md` 同步）
- [ ] `skrun list` 与 `skrun run <skill-name>`（或 `skrun serve` 联调）
- [ ] 实际调用核心 Tool 验证容器内只读根文件系统与输出行为（如适用）
- 补充验证说明（可选）：

## 规范与安全自查清单

提交前请对照 [`CONTRIBUTING.md`](../CONTRIBUTING.md) 与 [`docs/skill-developer-guide.md`](../docs/skill-developer-guide.md) 确认以下事项：

- [ ] 目录名、`skill.yaml` 的 `name:` 与 `SKILL.md` frontmatter 的 `name:` 完全一致，符合 `^[a-z0-9][a-z0-9_-]{0,63}$` 且不包含 `__`
- [ ] `SKILL.md` 非空，包含有效 YAML frontmatter（`name`、`description`）和清晰可执行的 Agent 工作流指引
- [ ] 遵循最小权限原则：优先 `network: none`（必要时使用最小 `allowlist` 而非 `full`）、最小 `workspace` 权限、仅声明必需的 `secrets` 键名，且未硬编码任何密钥或 Token
- [ ] 若为 `mode: command`：
  - OCI 镜像包含 `/bin/sh` 与 `sleep`，并兼容只读根文件系统（仅向 `/tmp` 或已授权 `rw` 的 `/workspace` 写入）
  - `command` 使用结构化 `argv` 数组，未将模板变量拼接进 `sh -c` / `bash -c`
  - 所有文件入参声明为 `type: file` 且显式指定 `access: ro` 或 `access: rw`，并在命令中引用 `/workspace/{{.param}}`
- [ ] 已尽量固定明确的 OCI 镜像版本标签（或 `digest: sha256:...`）
- [ ] 如新增 Skill 或变更其权限/工具列表，已同步更新 `README.md` 中的 Available Skills 表格
