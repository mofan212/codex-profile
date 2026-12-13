# 1. 记录范围

`CHANGELOG.md` 只记录用户在拉取、安装或使用新版本后需要感知或采取行动的重要变化，例如安装行为、能力增删、使用入口、外部依赖和兼容性变化。规则措辞、模型适配、内部执行策略、文档结构和排版优化由 Git 提交历史记录。

本文件自 2026-07-16 起维护；此前变化以 Git 提交历史为准。

# 2. 更新记录

日期节点按倒序排列。当天日期节点已存在时，将新变更追加到该节点的列表末尾；当天日期节点不存在时，在本节开头新增日期节点。

> 2026-12-12

- `gen-commit-message` 仅对存疑的未追踪文件询问是否纳入，自动排除的文件会在提交信息外列明。需要同时暂存文件时，请在调用时明确提出
- `node-http-fetch` 更名为 `call-http-api`，显式调用改用 `$call-http-api`，引用脚本的路径也需同步更新

> 2026-12-11

- 通用全局规则源码由 `profile/codex-global-rules.md` 更名为 `profile/global-rules.md`，供 Codex 与 Antigravity CLI 共用
- 安装脚本在用户主目录已存在 `.gemini` 时追加覆盖 `~/.gemini/GEMINI.md`，Skill 继续复用 `~/.agents/skills/`
- Codex 全局规则改为仅在目标目录已存在时同步，`--codex-home` 指定的目录同样适用。`.codex`、`.gemini`、`.dsh` 不存在时均跳过，不再自动创建 Codex 目录

> 2026-12-02

- `java-backend-code` 更名为 `java-backend-coding`

> 2026-09-17

- `~/.dsh/AGENTS.md` 的规则来源由 `profile/codex-global-rules.md` 改为新增的 `profile/dsh-global-rules.md`，Codex 与 DSH 全局规则可以分别维护；安装条件和目标路径不变，仍是用户主目录下已存在 `.dsh` 目录时安装

> 2026-09-15

- 移除 OpenCode 配置备份、独立安装脚本及相关说明，仓库不再提供 OpenCode 配置同步，本机已安装配置不受影响
- 安装脚本在用户主目录已存在 `.dsh` 时追加覆盖 `.dsh/AGENTS.md`，已存在 `.workbuddy` 时追加同步 `.workbuddy/skills/`，使用与 `.agents` 相同的整体替换和旧 Skill 清理逻辑，并独立维护安装清单。追加目标不受 `--codex-home`、`--agents-home` 影响，安装前可用 `--dry-run` 查看完整范围

> 2026-08-28

- `feat` 新增需求文档收敛终态和 Feature 级临时文件隔离；升级后，续跑状态写入 `.feat-tmp/<需求序号>-feat-state.md`，完成时只清理当前需求序号的临时文件

> 2026-08-25

- Codex 全局规则备份从 `profile/AGENTS.md` 更名为 `profile/codex-global-rules.md`，避免从 `profile/` 启动 Codex 时被误识别为项目规则；安装目标仍为 `~/.codex/AGENTS.md`
- Codex、OpenCode 安装脚本和旧版 Skill 清理脚本在真实覆盖或删除前新增交互确认

> 2026-08-24

- Skills 安装目录从 `~/.codex/skills/` 改为 `~/.agents/skills/`（Codex 和 OpenCode 共用）；`install.py` 新增 `--agents-home` 参数，用于指定 `.agents` 目录（默认 `~/.agents`），Skills 会安装到该目录下的 `skills/` 子目录
- 新增 `scripts/cleanup_legacy_codex_skills.py`，曾用旧版安装过的用户需运行一次，清理 `~/.codex/skills/` 中的旧安装
- 新增可公开同步的 OpenCode 配置和独立安装脚本，安装时从 `OPENCODE_CUSTOM_BASE_URL` 或交互输入注入实际 provider 地址

> 2026-08-14

- 新增 `goal-prompt`，可通过 `$goal-prompt` 手动生成用于新会话的 Goal 提示词
- 新增 `gen-commit-message`，可通过 `$gen-commit-message` 手动为当前项目变更生成 commit message
- `goal-prompt` 更名为 `gen-goal-prompt`，重新运行 `python install.py` 后会移除旧名称并安装新名称

> 2026-08-11

- 移除 `load-project-context`，重新运行 `python install.py` 后会移除已安装版本
- `ai-retrieval-docs` 更名为 `maintain-ai-context-docs`，并新增项目上下文路由维护与连通性检查，重新安装后生效

> 2026-08-04

- `feat` Skill 改为仅支持 `$feat` 手动调用，并禁用隐式调用

> 2026-07-16

- 删除 `coding-guidelines` Skill，并移除 `README.md` 中的对应条目
