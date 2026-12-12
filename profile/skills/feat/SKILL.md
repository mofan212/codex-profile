---
name: feat
description: 当用户显式调用 $feat 讨论方案、新建需求或从已有工作流产物续跑时，使用该 Skill。编排澄清、Spec、Ticket 拆分与实现、Review、AI 检索归档和需求文档收敛。
disable-model-invocation: true
---

# 1. 入口

仅通过 `$feat` 手动启动。按本轮意图从上到下匹配，采用首个命中的入口。

| entry | condition | action |
| --- | --- | --- |
| `read_only` | 只讨论、分析、检查进度或给出方案，包括要求先讨论、等确认再执行 | 按需只读核对资料，在对话中回答即止。即使描述了新需求或指定已有产物，也不写文件、不发布、不推进门禁。后续明确要求执行时重新判断入口 |
| `resume_feat` | 以既有需求文档、工作流目录、Ticket 或 `.feat-tmp/` 产物为续跑对象 | 先定位来源需求和对应 Ticket 集合。用户补充的描述作为变更核对，不另建草稿。仅指定新需求的存放目录不算续跑 |
| `new_feat` | 描述新需求，未要求续跑既有产物 | 进入 `draft_requirement`，不检查后续依赖 |
| `missing_context` | 无法确认任务或来源 | 🔴 CHECKPOINT：只问缺失的需求描述或可续跑的产物位置，明确后重新匹配 |

沿用已有授权，只推进到本轮指定的范围。限定单个 Ticket 时不修改其他 Ticket 或自动进入 Feature 归档。仅授权归档时，记录归档结论后报告下一步，保留需求原文和临时材料。已授权完整收尾时，归档通过后继续收敛并按环境规则清理。

# 2. 阶段与交接

续跑和每次交接时先按[续跑与证据](#3-续跑与证据)核对变化，再选择阶段。`next_state` 是正常去向，已有有效证据可跳过对应动作。命中门禁时按[门禁与引用](#5-门禁与引用)检查，通过后才推进。阻塞时保留已完成工作。

1. 先核对需求基线和本轮新增证据，再复用历史结论。仅在切片覆盖当前需求、Ticket 集合完整非空且全部 DoD 仍有效时，按归档、收敛、完成三行判断。
2. 仍有需求层缺口时，按澄清、整理、Feature DoR、拆分的顺序补最早缺口。已有 Ticket 但无法核实 Feature DoR 时只补相应检查，复用符合要求的 Ticket。分不清尚未拆分与列表不可访问时先查明原因。
3. 拆分后先补齐开工和完成条件。续跑整个 Feature 时覆盖全部 Ticket，限定单票时只补该票的定义，仍须核实其前置依赖。按[选择规则](#21-选择-ticket)确定当前 Ticket，依据该票的证据判断就绪、实现、Review 或 DoD。完成一项后在授权范围内重新选择，不跨 Ticket 比较阶段先后。

| state_id | detect_by | action | gate_id | read_key | next_state |
| --- | --- | --- | --- | --- | --- |
| `draft_requirement` | 新建需求 | 建档并初始化状态文件。立即暂停，只报文档路径、当前阶段和下一步提示 | - | `draft_protocol` | `clarify_requirement` |
| `clarify_requirement` | 草稿尚未澄清，或有影响范围和验收的业务歧义 | 澄清并回写稳定结论 | `clarification_written_back` | - | `refine_requirement` |
| `refine_requirement` | 已澄清，缺目标、非目标、验收标准等必要内容 | 按 Spec 结构补全原需求文档 | - | - | `feature_dor` |
| `feature_dor` | 需求已整理，Feature DoR 未通过、失效或无法核实 | 核验需求，按缺口补充或回到澄清 | `feature_dor_after_spec` | `readiness_checklists` | `split_tickets` |
| `split_tickets` | Feature DoR 有效，尚未拆分、拆分未完成或需调整切片 | 提出并确认拆分方案，在授权范围内落到 Ticket 载体 | `vertical_slice`、`feature_size_review` | `readiness_checklists` | `ticket_readiness` |
| `ticket_readiness` | 本次范围内的 Ticket 定义未齐，或选中 Ticket 的 DoR 尚未通过或需复核 | 补定义、选 Ticket，按条件校验代码事实，最后判定 DoR | `code_fact_check`、`ticket_dor_dod` | `readiness_checklists`、`code_fact_check` | `implement_ticket` |
| `implement_ticket` | 选中 Ticket 的 DoR 有效，待实现、实现中或需修正验收偏差 | 按项目技术栈和既有规则实现，补测试，执行验证并记录结果 | - | - | `review_loop` |
| `review_loop` | 实现已完成，Review 未通过、结论已失效、还有待处理意见或待执行的审查请求 | 恢复或选择策略，执行独立审查与修复循环 | `review_loop` | `review_loop` | `ticket_done` |
| `ticket_done` | 当前实现已有有效 Review 门禁结论，尚待 DoD | 核对完成证据并按需记录实现事实 | `ticket_dod` | `readiness_checklists`、`implementation_notes_template` | `ticket_readiness` 或 `archive_ai_docs` |
| `archive_ai_docs` | 全部 Ticket DoD 通过，归档结论缺失、失效或无法核实 | 核对整个 Feature 的检索价值和已有覆盖，按需归档，保留临时材料 | `archive_ai_docs` | `readiness_checklists` | `requirement_doc_convergence` |
| `requirement_doc_convergence` | 归档门禁已通过，需求尚未收敛或当前 Feature 临时文件仍在 | 收敛需求文档，确认职责边界后清理 | `requirement_doc_convergence` | `readiness_checklists` | `workflow_complete` |
| `workflow_complete` | 归档门禁仍有效、需求已收敛、当前 Feature 临时文件已清理 | 报告完成，不重建状态文件或重跑门禁 | - | - | - |

## 2.1 选择 Ticket

收到 Review 回传时，先根据 Ticket、受审差异和待审记录核对归属。🔴 CHECKPOINT：仍有多个候选或与用户指定对象冲突时，只确认归属，明确前不记轮次、不改状态。下方编号顺序只用于选择工作，不用于分配回传结果。

1. 用户指定的 Ticket 优先。核实归属、依赖和门禁，已完成则报告已有结论，受阻则说明具体原因，不改做其他 Ticket。
2. 未指定时，先恢复依赖已满足且正在实现、等待 Review 或待 DoD 的 Ticket。没有进行中的可选项，才选其他依赖已满足的未完成 Ticket。同级按编号升序，无编号时沿用项目既有顺序。
3. 前置 Ticket 的 DoD 有效、必要配置、数据和外部条件已就绪，才算依赖满足。仅列出依赖或标记 `ready-for-agent` 不足以开工。选中后复核 DoR，发现缺口先补齐，已实现的部分按证据续跑。
4. 🛑 STOP：未完成 Ticket 全部受阻时列出缺失、未完成或成环的依赖，解除后重选。不得把受阻当作完成或继续归档。

# 3. 续跑与证据

先从需求文档、Ticket 列表定位当前 Feature，再按需查看状态文件、实现沉淀、验证与 Review 摘要、正式检索文档和相关代码。按各自职责核对事实，持久产物优先于状态缓存，状态缓存优先于旧需求正文中的过程记录。无法定位或证据冲突无法消解时走[异常恢复](#6-异常恢复与报告)。

**已归档 Feature 重开**　对照收敛后的需求、原 Ticket 的范围和历史 DoD、归档依据或可核实的历史版本，确认上次完成的范围。单凭临时文件缺失或 Ticket 已关闭不能推定完成。

- 需求基线未实质变化且历史完成范围可核实时，沿用澄清、Spec 和 Feature DoR。即使某个 Ticket 的当前 DoD 已失效，也只从受影响 Ticket 最早失效的门禁续跑，不为证明历史结论重建已清理的材料。
- 更新 Ticket 时保留上次通过的范围和依据，当前验证、Review 和 DoD 单独判定。历史记录不足时只补核缺失的结论，需求有实质变化时按下表处理。

## 3.1 门禁失效

按实际内容与上次通过时的范围判断。先处理变化，再复用结论，包括从已完成的 Feature 续跑。只撤销依赖已变化事实的结论，保留原记录和未受影响的工作。多项命中时先补最早缺口。

| change | action |
| --- | --- |
| 需求范围、业务规则、兼容约束或验收标准实质变化 | 将 `feature_dor` 置为 `pending`。有新歧义才将 `clarification` 置为 `pending` 并重开澄清。重验后核对切片覆盖和依赖，补拆或调整受影响的 Ticket |
| Ticket 目标、依赖、验收或实现前假设变化 | 重新检查该 Ticket 和受影响后继的依赖、代码事实与 DoR。已有实现按新标准复验，原证据覆盖不到的 Review 和 DoD 重新检查 |
| 用户明确要求为已通过或已跳过 Review 的 Ticket 追加审查 | 保留历史结论和轮次，重开该票的 `review_loop`，待请求完成后再核对 DoD。已有相同请求在等待结果时不重复发起 |
| 已通过或已归档的 Ticket 收到新的 Review 意见或验证失败证据 | 先核实是否影响当前实现。未决风险未排除前不沿用完成结论。有效阻塞意见重开该票的 `review_loop`，相关验证失败先处理验证缺口。重复回传、已排除的误报不重开 |
| Review 后又修改相关实现、测试、配置或交付文档 | 旧验证、Review 和 DoD 不覆盖新改动。补受影响验证，按当前有效策略复查新差异，原跳过决定未覆盖新改动时重新选择，再执行 DoD |
| 实现事实、检索价值或正式文档覆盖发生变化 | 原归档结论不再适用时置 `ai_docs=pending`，包括原先无需建档、现在出现长期事实。仅检索文档滞后且 Ticket 证据仍有效时直接补归档。需求需再收敛时 `requirement_convergence=pending` |
| 仅排版、等义措辞或无关改动 | 沿用已有结论，不凭日期、文件变动或会话切换重跑门禁 |

## 3.2 最小状态

未完成 Feature 使用需求文档同级的 `.feat-tmp/<需求序号>-feat-state.md`。保留文件名前缀的位数和前导零作为 `feature_id`，`source_requirement` 相对于 `.feat-tmp/` 父目录。沿用以下字段：

```yaml
---
feature_id: "10"
source_requirement: "10-订单超时处理-需求文档.md"
current_state: "clarify_requirement"
clarification: "pending"
feature_dor: "pending"
ai_docs: "pending"
requirement_convergence: "pending"
updated_at: "YYYY-MM-DD"
---
```

- `current_state` 表示下一未完成阶段，使用表中的 `state_id`。推进或结论失效后，在授权范围内更新该字段、相应结论和 `updated_at`。本轮只允许修改 Ticket 时，保留状态文件，在回复中说明实际进度。`ai_docs` 用 `pending`、`current` 或 `not_required`，其余结论用 `pending` 或 `passed`。
- 文件缺失时从旧产物恢复可证实的结论。仍需记录后续工作且获准写入时补建。归档和收敛已核实、仅剩清理或已经完成时不重建文件。
- Ticket 级状态、依赖、验证、Review 进度和 DoD 写入对应 Ticket。当前 Feature 临时文件仅含上述状态文件及 `.feat-tmp/tickets/<需求序号>-*-实现沉淀.md`。
- 续跑时，采用临时文件中的证据、写入或清理这些文件前先核对编号和来源。🔴 CHECKPOINT：目标路径被其他需求占用，或同号材料与来源冲突时，保留原件，确认归属并解决路径冲突后再继续受影响的动作。不得覆盖、擅自改号或宣布收尾完成。其他编号和无关文件保留，不阻塞当前需求。

# 4. 专用 Skill 与文档边界

只检查当前动作的依赖。先复用已提供且可核实的产物。只需结构或方法时，在允许读取的范围内参考相应资料。需要完整执行时，先声明所用 Skill，确认当前环境允许调用且动作已获授权。手动入口不因调用 `$feat` 自动启用，不能调用时不代为执行其完整流程。

| state | collaboration | required_evidence |
| --- | --- | --- |
| `clarify_requirement` | 用 `grill-with-docs` 或已有澄清结果，按项目约定维护领域词表和必要 ADR | 相关领域文档、项目上下文或用户提供的等价资料 |
| `refine_requirement` | 默认只参考 `to-spec` 的结构或合并已有 Spec。仅用户明确要求发布或独立 Spec 时进入对应流程 | 澄清结论和来源需求。默认不创建第二份权威 Spec 或 Spec Ticket |
| `split_tickets` | 参考 `to-tickets` 的垂直切片方法或核验现成拆分。方案列出每项交付行为和阻塞关系，用户确认粒度和依赖后再写入 | 方案需要有效 Feature DoR 和领域依据。写入前确认载体与项目实际要求的状态、标签约定 |
| `archive_ai_docs` | 需要写入正式文档时，用 `maintain-ai-context-docs` 的需求文档驱动流程，传入当前需求、Ticket、对应实现沉淀和代码依据。由该 Skill 处理命名、编号占用、复用和路由 | 归档判定需要可核实的事实。仅生成或更新文档时依赖该 Skill |

- 拆分方案获认可与授权发布分别判断。完整 `to-tickets` 流程涉及写入，调用前核对范围。远端建单、更新、打标签和建立阻塞关系均须有相应授权。🔴 CHECKPOINT：确需发布且授权不明时说明目标与影响，确认后再写。已明确授权不重复询问。仅请求方案时交付方案即止，未写入载体的切片不算已创建的 Ticket。
- 本地按对应载体约定写入。`to-tickets` 本地模式每票一文件，项目已有合并清单可用于续跑，不擅自迁移或另建一套。未启用标签管理且当前操作无需标签时跳过该检查。缺少必要项目配置时可用 `setup-matt-pocock-skills` 或等价说明补齐。
- 实现阶段按项目入口渐进读取，缺少路由时用普通文档和源码定位。按技术栈选用适合的实现 Skill，不绑定语言、框架或具体实现 Skill。

| document | authority_scope |
| --- | --- |
| 需求文档 | 问题、目标、范围、非目标、稳定业务规则、验收标准、兼容性和有效约束 |
| 领域词表（如 `GLOSSARY.md` 或 `CONTEXT.md`）与 ADR | 前者维护稳定领域语言、模型和模块边界，后者记录长期技术决策、备选方案与取舍 |
| Ticket | 单个垂直切片的范围与非范围、验收、依赖、验证、门禁和当前进度 |
| `.feat-tmp/` | Feature 续跑缓存和分 Ticket 的实现事实，供归档使用 |
| 正式 AI 检索文档 | 已实现的入口、调用链、配置、验证命令和排查关键词，不收录未实现设想 |

# 5. 门禁与引用

门禁只判定能否交接。详细步骤和通过证据按阶段的 `read_key` 查对应章节，检查未通过时按缺口处理，不推进依赖该结论的动作。

| gate_id | continue_when |
| --- | --- |
| `clarification_written_back` | 稳定结论已合并到需求文档，必要的领域资料或 ADR 已同步或有合理跳过依据，`clarification=passed` |
| `feature_dor_after_spec` | Feature DoR 必需项全部通过，`feature_dor=passed` |
| `vertical_slice` | 每个切片有可验收的完整行为，前置依赖明确 |
| `feature_size_review` | 数量多或依赖复杂时已复核 Feature 边界。需拆分 Feature 时先更新需求范围并重验 Feature DoR，再确认切片 |
| `ticket_dor_dod` | 本轮范围内的 Ticket 均已定义 DoR 和 DoD。选中 Ticket 已满足依赖、适用的 `code_fact_check` 和全部 DoR 检查项 |
| `code_fact_check` | 适用时已校验，阻塞级差异已解决，非阻塞差异已记录依据。完成前不得修改实现 |
| `review_loop` | 已解决有效阻塞问题。Ticket 有覆盖当前改动的独立 Review 通过结论，或用户明确跳过的范围覆盖当前改动且已记录原因和风险 |
| `ticket_dod` | Ticket DoD 全部适用项已通过，包括验证与实现沉淀，结论已写入 Ticket |
| `archive_ai_docs` | 正式文档覆盖需长期保留的事实（`current`），或已核实整个 Feature 无需建档且有可追溯依据（`not_required`）。缓存值不能单独证明通过 |
| `requirement_doc_convergence` | 需求只保留长期基线，过程信息已妥善处理，归属已核实的当前 Feature 临时文件已清理 |

| read_key | trigger | reference | skip_when |
| --- | --- | --- | --- |
| `draft_protocol` | 创建需求草稿，按协议读取模板 | [draft-protocol.md](references/draft-protocol.md) | 已有可续跑产物 |
| `readiness_checklists` | 检查 Feature DoR、Ticket DoR、Ticket DoD、垂直切片或归档收敛，只读对应节 | [readiness-checklists.md](references/readiness-checklists.md) | 当前动作不涉及这些检查 |
| `code_fact_check` | 实现涉及代码事实，或验收依赖当前源码、测试、配置或调用入口，包括仅改文档的情况 | [code-fact-check.md](references/code-fact-check.md) | 无相关假设且验收不依赖代码事实，或已有校验仍覆盖当前事实 |
| `review_loop` | 首轮选择、接收结果、修复复查、追加审查或恢复未完成 Review | [review-loop.md](references/review-loop.md) | 当前实现已有有效门禁结论且无待处理意见或审查请求 |
| `implementation_notes_template` | Ticket DoD 检查要求新增或补齐实现沉淀 | [implementation-notes-template.md](references/implementation-notes-template.md) | 无需沉淀或已有记录完整 |

# 6. 异常恢复与报告

遇到产物缺失、依赖不可用、验证失败或依据不足、阶段无法判定或发现跳过门禁时，读取[异常恢复](references/failure-and-antipatterns.md)。已有对应门禁处理规则时直接执行，正常推进时跳过。

每次推进简报当前阶段和 Ticket、读取或更新的关键文档、门禁结论、下一步或待确认的最关键问题。建档按入口约定简报，Review 按对应协议提供提示词。完成报告以实际验证和归档证据为准。
