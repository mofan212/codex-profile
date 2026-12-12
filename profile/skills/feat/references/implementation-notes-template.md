# 1. Ticket 实现沉淀模板

~~~markdown
# 1. Ticket 实现沉淀

## 1.1 记录规则

本文只记录单个 Ticket 已验证的实现事实，供后续 `maintain-ai-context-docs` 归并为正式 AI 检索文档。

Review 摘要只保存在对应 Ticket。不要记录未实现设想、讨论过程、临时猜测或调试流水。

## 1.2 Ticket 信息

```yaml
requirement_doc: ""
ticket: ""
completed_at: ""
changed_files:
  - ""
```

## 1.3 实现事实

- ""

## 1.4 验证记录

```yaml
validation_commands:
  - ""
validation_results:
  - ""
```

## 1.5 AI 检索提示

```yaml
retrieval_keywords:
  - ""
```

~~~

# 2. 使用规则

执行 Ticket DoD 时，若有需要保留的实现事实，在需求文档同级目录创建或更新 `.feat-tmp/tickets/<需求序号>-<Ticket序号>-<Ticket简述>-实现沉淀.md`。`requirement_doc` 使用相对于 `.feat-tmp/` 父目录的来源需求路径，`ticket` 标明对应 Ticket。
