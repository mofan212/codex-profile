# 1. 项目定位与修改范围

本仓库备份 Codex Profile。用户要求修改规则、Skill、提示词或更新配置时，默认修改仓库源码。

| 修改对象 | 默认目标 |
| --- | --- |
| 当前仓库的 AI 行为规则 | 根目录 `AGENTS.md`，仅约束本仓库，不参与安装 |
| 通用、Codex 或 Antigravity CLI 全局规则 | `profile/global-rules.md` |
| DSH 全局规则 | `profile/dsh-global-rules.md` |
| 共享 Skill | `profile/skills/` |
| 提示词 | `prompts/`，不参与安装 |

- 变更 `prompts/` 下的内容前，先读取 `prompts/AGENTS.md`。其他任务跳过
- 目标位置冲突时，先请用户明确目标。修改工作区外文件前，说明范围和影响并取得授权
- 仅在用户明确要求安装、同步到本机或直接修改已安装配置时，才更改本机配置。执行安装或清理脚本时遵守下文的二次确认要求

# 2. Skill 编写规则

## 2.1 描述与调用

- `SKILL.md` 的 `description` 和正文、`agents/openai.yaml` 的 `short_description` 和 `default_prompt` 优先使用中文。兼容英文触发时可补充英文短语
- `description` 写清能力和适用场景。容易误触发或与其他 Skill 混淆时，补充区分条件。手动调用的 Skill 可直接描述用途
- `default_prompt` 直接说明执行原则、边界和输出要求。`default_prompt` 和 `description` 都应保持 Agent 中立，只有在特定 Agent 或产品本身是任务对象时才提及其名称
- 仅当 Skill 定位为手动入口或用户明确禁止自动调用时，同时设置 `SKILL.md` frontmatter 的 `disable-model-invocation: true` 和 `agents/openai.yaml` 的 `policy.allow_implicit_invocation: false`

## 2.2 执行与上下文

- 优先保证触发准确、执行步骤明确、上下文按需加载。根据内容选择表达形式，避免重复和不必要的结构化
- Skill 或项目规则涉及是否继续执行时，写清触发条件、暂停范围、处理动作和恢复条件。能自行补齐的前置条件先在授权范围内补齐，需要用户决策时说明影响并询问，不影响执行的差异不阻塞任务。只暂停受影响的动作，继续其他已授权且不受阻的工作
- 按需读取 `references/` 时，写清读取条件和目标文件。分支容易混淆时再说明跳过条件。具体规则在对应文件中维护，跨流程跳转须有明确条件，避免循环加载和重复执行
- 引用 Skill 内已有文件时优先使用相对路径链接。跨章节引用优先使用语义明确的 Markdown 锚点链接，避免依赖章节编号或相对位置（如「第 4 节」「下节」）。相邻内容无需跳转时可直接描述
- 示例路径、待创建文件和链接语法示例使用代码格式，避免产生失效链接

# 3. 验证

- 按变更影响优先运行仓库已有的相关测试。完整回归在仓库根目录运行 `python -m tests`，需要 Node.js 和 `tests/requirements.txt` 中的 Python 依赖。Windows 下遇到中文解码错误时，先用 Python UTF-8 模式重试
- 新增或修改 Skill 后，核对描述与正文、`agents/openai.yaml` 字段及语言、调用策略、文件引用和 README 同步情况。可运行 `python -m unittest tests.test_skill_assets tests.test_skill_invocation_policy` 检查元数据、调用策略、链接和 Skill 列表
- 新增 Skill 或调整触发条件、执行流程、权限边界、协作关系或输出要求时，复核受影响的正常和异常分支、上下文加载范围及跨文件一致性。检查 `tests/skills/` 下的相关用例，按行为变化同步输入与预期
- 仓库测试会检查 `test-prompts.json` 对应的 Skill 是否存在、用例字段是否完整及 ID 在各自文件内是否唯一，不执行用例中的任务。交付时区分静态检查与实际行为验证，简述关键结果和未验证的风险

# 4. 同步维护

## 4.1 README 与安装脚本

`README.md` 面向用户，项目级 AI 行为规则写在根目录 `AGENTS.md`。除用户明确要求外，仅在以下变化影响说明时更新相应内容。

- 新增、删除、重命名 Skill，或改变主要能力、调用方式、使用入口时，更新 Skill 列表和使用说明。沿用现有分类，必要时新增类别
- Skill 之间的软依赖、切换关系或协作边界变化时，更新软依赖关系说明
- `feat` 工作流的阶段、门禁、依赖、文档边界、实现沉淀规则或目录结构变化时，更新受影响的工作流说明、依赖声明和 Skill 列表
- Skill 目录结构或安装行为变化时，更新受影响的路径、列表和安装说明

目录变化影响 Skill 发现、安装或清理时，同步调整 `scripts/install_codex_profile.py`。

## 4.2 重要更新日志

默认不修改 `CHANGELOG.md`。只有变更符合下表的记录条件，且能明确说明用户在拉取、安装或使用新版本后需要了解什么或采取什么行动时，才记录。实现细节留在 Git 提交历史中。

| trigger | skip_when |
| --- | --- |
| 新增、删除或重命名 Skill，或增删面向用户的能力 | 仅调整内部规则、模型适配、文案、文档结构或排版 |
| 安装或卸载的目标目录、覆盖范围或清理范围变化 | 仅调整脚本内部的校验、容错或回滚机制 |
| 用户的使用入口、必要操作、外部依赖或兼容要求变化 | 仅调整 Skill 内部脚本的参数、默认值或执行策略 |

- 用无序列表直接写明每项重要变更对用户的影响和必要操作，不拆分为 `变更`、`原因`、`影响` 等字段
- 日期使用 `> YYYY-MM-DD` 格式，按日期倒序排列。当天已有记录时，追加到当天列表末尾。否则，在维护起始时间说明后插入当天日期和条目

# 5. 安装与清理

- 安装入口为 `install.py`，实现位于 `scripts/install_codex_profile.py`。安装会覆盖目标全局规则，整体替换同名 Skill 目录，不保留目录内的额外文件。各目标只清理自身安装清单中记录、但仓库已移除的 Skill
- `scripts/cleanup_legacy_codex_skills.py` 仅用于一次性清理旧版安装，删除旧安装清单记录的 Skill 和清单本身
- 执行前对照 README 的安装说明和脚本实际行为，优先用 `--dry-run` 核对来源和全部目标。自定义目标路径时仍要检查用户主目录下的追加目标。预演无需二次确认
- 通过上述脚本实际安装到本机或清理已安装内容前，必须向用户说明本次覆盖、替换和删除的具体范围，获得二次确认后再传入 `--yes` 执行

# 6. Git 提交信息规则

为当前仓库生成 Git commit message 时，使用 `<scope>: <中文变更摘要>` 格式，并按主要变更对象选择 `scope`。

| 主要变更对象 | 作用域 | 示例 |
| --- | --- | --- |
| 单个 Skill | 与 Skill 目录名一致 | `chinese-markdown: 完善 Mermaid 流程图规则` |
| 备份的全局规则 `profile/global-rules.md`、`profile/dsh-global-rules.md` | `global-rules` | `global-rules: 完善本地文件链接引用规则` |
| 根目录规则、安装脚本、仓库文档和版本控制配置等仓库自身内容 | `repo` | `repo: 规范 Git 提交信息作用域` |
| 多个不可拆分的 Skill | `skills` | `skills: 统一跨 Skill 的路由规则` |

- `scope` 按提交的主要目的确定，不按发生改动的文件数量确定
- Skill 变更引起的 `README.md`、`install.py`、`scripts/install_codex_profile.py` 或 `CHANGELOG.md` 配套同步，仍使用对应 Skill 名称
- 全局规则变更引起的仓库说明同步，仍使用 `global-rules`
- 一个提交包含多个相互独立的主要目的时，优先拆分提交
