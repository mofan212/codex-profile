# Codex Profile

个人通用全局规则、DSH 全局规则和共享 Skills 的备份仓库。

> [!WARNING]
> 执行 `python install.py` 真实安装时，`profile/skills/` 中的同名 Skill 会 **整体替换** 各安装目标中的对应目录，不会合并，也不会保留同名目录中的额外文件。脚本上次安装过、但当前 `profile/skills/` 已不存在的 Skill 也会被删除，其他 Skill 保留。全局规则会覆盖已存在目标目录中的 `AGENTS.md` 或 `GEMINI.md`。请先用 `python install.py --dry-run` 确认同步范围，真实执行时会再提示确认。

当前包含：

- `AGENTS.md`：当前仓库的规则（约束 AI 在本仓库的行为）
- `CHANGELOG.md`：重要更新、影响范围和必要操作的记录
- `profile/global-rules.md`：Codex 与 Antigravity CLI 共用的全局规则
- `profile/dsh-global-rules.md`：个人 DSH 全局规则
- `profile/skills/`：个人自定义 Skills
- `prompts/`：尚未充分验证或暂不足以沉淀为 Skill 的提示词
- `install.py`：Windows、macOS、Linux 通用全局规则与 Skills 安装入口

# 使用和更新方式

根目录 `install.py` 按以下规则安装，`~` 表示当前用户主目录：

| 仓库来源 | 默认安装位置 | 安装条件 |
| --- | --- | --- |
| `profile/global-rules.md` | `~/.codex/AGENTS.md` | 目标目录已存在，可用 `--codex-home` 指定已有目录 |
| `profile/global-rules.md` | `~/.gemini/GEMINI.md` | 用户主目录下已存在 `.gemini` 目录 |
| `profile/skills/` | `~/.agents/skills/` | 始终安装，可用 `--agents-home` 指定目标父目录 |
| `profile/dsh-global-rules.md` | `~/.dsh/AGENTS.md` | 用户主目录下已存在 `.dsh` 目录 |
| `profile/skills/` | `~/.workbuddy/skills/` | 用户主目录下已存在 `.workbuddy` 目录 |

各目录独立检测，`.codex`、`.gemini`、`.dsh`、`.workbuddy` 不存在或不是目录时跳过，不主动创建。`--codex-home` 指定的目录也必须已存在。共享 Skills 仍会创建缺失的 `.agents/skills/`，也会为已存在的 `.workbuddy` 创建缺失的 `skills/`。`.gemini`、`.dsh`、`.workbuddy` 固定从用户主目录检测，不受 `--codex-home`、`--agents-home` 影响。全部安装目标共用一次确认，`--dry-run` 只展示计划。

Antigravity CLI 的全局规则直接复制到 `~/.gemini/GEMINI.md`，Skill 复用 `~/.agents/skills/`，安装脚本不向 `.gemini` 复制 Skill。

WorkBuddy 与 `.agents` 使用相同的 Skill 替换和清理逻辑，两处分别在各自目录下维护 `.agents-profile-install.json`，仅清理各自清单记录的旧 Skill。

常用命令：

```powershell
# 安装或同步全局规则和 Skills
python install.py

# 预演安装计划
python install.py --dry-run

# 自定义 Codex 全局规则和 Skills 的安装位置（Codex 目标目录须已存在）
python install.py --codex-home C:\Users\YourName\.codex --agents-home C:\Users\YourName\.agents

# 跳过交互确认
python install.py --yes
```

从旧版本升级（Skills 曾安装到 `~/.codex/skills/`）时，先运行一次清理脚本，再安装：

```powershell
python scripts/cleanup_legacy_codex_skills.py --dry-run
python scripts/cleanup_legacy_codex_skills.py
python install.py
```

清理脚本同样会在删除前要求确认，可用 `--yes` 跳过。

# Skill 软依赖关系

部分 Skill 在职责边界处会提示切换到另一个 Skill，安装时建议一并保留。

```mermaid
flowchart TD
    subgraph feat_workflow ["feat 工作流"]
        feat(["feat"])
        grillWithDocs["grill-with-docs"]
        toSpec["to-spec"]
        toTickets["to-tickets"]
        maintainAiContextDocs["maintain-ai-context-docs"]
    end

    subgraph java_coding ["Java 编码"]
        javaBackendCoding["java-backend-coding"]
        javaNaming["java-naming"]
    end

    feat -->|需求澄清| grillWithDocs
    feat -->|参考 Spec 结构| toSpec
    feat -->|切片方案与按需发布| toTickets
    feat -->|按需写入检索文档与维护路由| maintainAiContextDocs
    javaBackendCoding -->|命名协作| javaNaming

    style feat fill:#4f46e5,color:#fff,stroke:#3730a3
    style grillWithDocs fill:#0ea5e9,color:#fff,stroke:#0284c7
    style toSpec fill:#0ea5e9,color:#fff,stroke:#0284c7
    style toTickets fill:#0ea5e9,color:#fff,stroke:#0284c7
    style maintainAiContextDocs fill:#10b981,color:#fff,stroke:#059669
    style javaBackendCoding fill:#f59e0b,color:#fff,stroke:#d97706
    style javaNaming fill:#f59e0b,color:#fff,stroke:#d97706
```

`maintain-ai-context-docs` 负责生产和维护 AI 上下文入口、检索入口、检索说明，以及项目既有启动承载文档中的必要上下文路由。普通任务直接遵循项目已有规则和入口渐进加载上下文，不再依赖独立的上下文消费 Skill。

具体用哪些编码 Skill 由项目技术栈决定。Java 后端开发中，`java-backend-coding` 在明确的命名任务或需要判断职责、命名语义时配合 `java-naming`，常规命名直接沿用项目约定。

# Skill 列表

## feat 工作流技能

这套个人工作流的设计背景、使用方式和实践取舍，可参考文章：[AI 保守派的编码实践](https://mofan212.github.io/posts/AI-Coding-The-Conservative-Way/)。

外部依赖来自 [mattpocock/skills](https://github.com/mattpocock/skills)，按阶段使用。`$feat` 可以复用已有澄清结论、Spec 和 Ticket。仅限手动调用的外部 Skill 需要单独启动，已有结果可以直接交回 `$feat` 续跑。

| 名称 | 类型 | 一句话用途 |
| --- | --- | --- |
| `setup-matt-pocock-skills` | 外部依赖 | 按需配置 Ticket 载体、领域资料和启用的标签管理，已有等价约定可复用 |
| `grill-with-docs` | 外部依赖 | 基于需求文档和项目领域文档澄清需求 |
| `to-spec` | 外部依赖 | 默认只参考 Spec 结构完善原需求文档，独立 Spec 或发布需明确提出 |
| `to-tickets` | 外部依赖 | 按垂直切片拟定交付行为和依赖关系，完整流程涉及写入 Ticket 载体 |
| `feat` | 本仓库维护 | 通过 `$feat` 手动讨论方案、新建需求或续跑，按需求与 Ticket 的有效证据推进门禁、Review、归档和收敛 |
| `maintain-ai-context-docs` | 本仓库维护 | 生产和维护 AI 检索文档、上下文入口及项目既有启动路由的连通性 |

- **讨论与建档**　只讨论方案、分析需求或查询进度时，`$feat` 只在对话里回答，不创建文件或更新状态。正式建档时，遇到已有状态文件或实现沉淀占用候选编号，会顺延到首个可用编号。建好草稿后暂停。
- **拆分与发布**　可以只生成切片方案。发布到远端需要明确的写入授权，确认切片方案本身不包含这项授权。`to-tickets` 本地模式每个 Ticket 一个文件，已有合并清单仍可用于续跑。
- **选择 Ticket**　只处理一个 Ticket 时，核实其开工条件、完成条件和前置依赖，其他独立 Ticket 缺少定义不影响开工。继续整个 Feature 时，先补齐全部 Ticket 的条件定义，优先恢复依赖已满足的进行中任务，再按编号选择可开工项。如果恢复的 Ticket 仍在等待外部 Review，不自动启动其他独立 Ticket。没有可选项且仍有未完成任务时会列出阻塞关系。
- **续跑与验证**　已归档需求仅修改实现时，可从需求基线和历史完成依据恢复早期结论，无需找回已清理的临时文件。跳过 Review 后仍需通过必要验证。无法排除的回归会阻止 Ticket 关闭。
- **Review 回传**　策略、轮次、待处理项和结论统一保存在对应 Ticket。旧版实现沉淀中的 Review 摘要仍可用于续跑。可在回传时改选复查方式，也可为已完成的 Ticket 追加审查。切换方式会保留既有意见和轮次，跳过后续审查仍需修复并验证已确认的阻塞问题。多个 Ticket 同时等待回传时，先根据 Ticket 编号、受审改动和待审记录判断结果归属，无法确定时会请你确认。同轮补报不增加轮次，确认的阻塞问题会重新打开对应的 Review 和 DoD。
- **恢复已审内容**　恢复到独立 Review 通过的版本并复验通过后，若原结论仍覆盖当前改动，且没有未决意见或待完成的审查请求，就沿用原结论，不重复送审。仍需重新核对 DoD。
- **归档与收尾**　已有检索文档覆盖时直接复用。核实整个 Feature 没有长期检索价值时，可记录依据并以 `ai_docs=not_required` 通过归档，无需创建空文档。依据不足时保留临时材料。只做归档时止于归档结论，完整收尾还包括需求收敛和清理。
- **临时文件**　未完成 Feature 的最小状态保存在需求文档同级的 `.feat-tmp/<需求序号>-feat-state.md`，Ticket 实现沉淀保存在 `.feat-tmp/tickets/<需求序号>-*-实现沉淀.md`。收尾时先清理当前需求的沉淀，最后删除状态文件。清理中断后只处理残留文件。同号文件指向不同需求时，会先保留原件并确认归属。

AI 检索归档由 `maintain-ai-context-docs` 统一命名：优先更新同主题已有文档，首次新建时优先使用需求文档的相邻编号，已占用则使用当前目录最大编号的下一号。

<details>
<summary>🔄 &nbsp;<b>feat 工作流详细阶段图</b></summary>

**① 需求阶段**

```mermaid
flowchart LR
    request(["📋 用户需求"])
    docs["创建需求草稿和状态文件"]

    subgraph clarify ["需求澄清与拆分"]
        grill["需求澄清\ngrill-with-docs"]
        spec["需求整理\nto-spec"]
        ready{{"Feature DoR"}}
        tickets["拟定并确认切片方案\nto-tickets"]
        define["定义每个 Ticket 的 DoR 和 DoD"]
    end

    slice(["🎯 选择切片 Ticket"])

    discussion["只读回答"]
    request -->|只讨论方案| discussion
    request -->|新建需求| docs -->|暂停后续跑| grill
    grill --> spec --> ready -->|通过| tickets
    tickets -->|按授权写入| define --> slice

    style request fill:#6366f1,color:#fff,stroke:#4f46e5
    style ready fill:#475569,color:#fff,stroke:#334155
    style slice fill:#6366f1,color:#fff,stroke:#4f46e5
    style grill fill:#0ea5e9,color:#fff,stroke:#0284c7
    style spec fill:#0ea5e9,color:#fff,stroke:#0284c7
    style tickets fill:#0ea5e9,color:#fff,stroke:#0284c7
```

**② 实现阶段**

```mermaid
flowchart LR
    slice(["🎯 选择依赖已满足的 Ticket"])

    subgraph impl ["实现"]
        locate["按项目规则\n渐进加载必要上下文"]
        verify["按需校验代码事实"]
        ready{{"Ticket DoR"}}
        implement["实现代码与测试"]
    end

    review{{"📝 Review Loop\nSubagents / 外部 Review / 跳过 Review"}}
    dod{{"Ticket DoD"}}
    more{"还有未完成 Ticket？"}
    archive{"核实检索价值与覆盖"}
    writeDocs["生成或更新检索文档\nmaintain-ai-context-docs"]
    archived["归档通过"]
    converge(["✅ 需求文档收敛\n清理临时工作流信息"])

    slice --> locate --> verify --> ready
    ready -->|通过| implement -->|验证| review
    review -->|门禁满足| dod
    dod -->|补齐完成证据| dod
    dod -->|实现变化后重新验证| review
    dod -->|"✅ 通过"| more
    more -->|"是"| slice
    more -->|"否，全部 Ticket DoD 通过"| archive
    archive -->|需写入| writeDocs -->|核实覆盖| archived
    archive -->|已有覆盖或经核实无需创建| archived
    archived -->|完整收尾| converge
    review -->|修复并验证后仍需复查| review

    style slice fill:#6366f1,color:#fff,stroke:#4f46e5
    style review fill:#475569,color:#fff,stroke:#334155
    style dod fill:#475569,color:#fff,stroke:#334155
    style more fill:#475569,color:#fff,stroke:#334155
    style archive fill:#10b981,color:#fff,stroke:#059669
    style converge fill:#10b981,color:#fff,stroke:#059669
    style locate fill:#10b981,color:#fff,stroke:#059669
    style verify fill:#10b981,color:#fff,stroke:#059669
    style implement fill:#10b981,color:#fff,stroke:#059669
```

</details>

## 会话辅助技能

| 名称 | 一句话用途 |
| --- | --- |
| `gen-goal-prompt` | 仅通过 `$gen-goal-prompt` 手动调用，生成可复制到新会话的 Goal 提示词 |
| `gen-commit-message` | 仅通过 `$gen-commit-message` 手动调用，按项目规则或当前用户近期提交生成 commit message |

## 编码技能

| 名称 | 一句话用途 |
| --- | --- |
| `java-naming` | 设计和评审 Java 后端命名 |
| `java-backend-coding` | 指导 Java 后端代码修改、测试和验证反馈 |

## 通用技能

| 名称 | 一句话用途 |
| --- | --- |
| `chinese-markdown` | 新建、排版或审查中文 Markdown，按需新建或整理 Markdown 内的 Mermaid `flowchart` |
| `call-http-api` | 使用 Node.js 内置客户端调用、串联和验证 HTTP 接口，支持生成请求脚本和按字段提取响应 |

# 不同步内容

以下内容属于本机状态、凭据、缓存或会话历史，不纳入同步：

`sessions/`、`archived_sessions/`、`log/`、`tmp/`、`sqlite/`、`plugins/`、`*.sqlite`、`history.jsonl`
