# 类名组合

使用大驼峰，优先用名词或名词短语。用稳定的业务词说明对象、动作或边界，角色后缀应能表达主要职责。领域对象可以直接用业务名，如 `Order`。避免把页面文案、临时需求名或多个相近的后缀堆进类名。

| 主要语义 | 示例 |
| --- | --- |
| 业务对象及其角色 | `PaymentHandler`、`InventoryTracker` |
| 明确的动作或命令 | `CreateOrderHandler`、`ValidatePaymentCommand` |
| 调用边界和方向 | `OrderResponse`、`PaymentCallback` |
| 领域能力与基础设施 | `OrderMetricReporter`、`TraceContextPropagator`、`PaymentHandlerRegistrar` |
| 执行链路或协议结构 | `AuthenticationFilterChain`、`RequestCodec`、`MessagePacket` |

类名过长时先判断主要职责。只有实际承担对应设计模式的职责时才使用该模式的名称。

# 接口、实现类与测试类

- 接口表达能力或契约，如 `PaymentHandler`、`ValueResolver`，默认不加 `I` 前缀。
- 实现类优先说明与其他实现的差异，如 `DefaultValueResolver`、`ExpressionValueResolver`。有稳定接口且可能存在多个实现，或项目有明确惯例时，可用 `Impl`。
- 提供共享行为的抽象类可用 `Abstract` 或 `Base` 前缀，如 `AbstractOrderCommandHandler`。
- 测试类通常用被测类名加 `Test`，如 `PaymentHandlerTest`。
