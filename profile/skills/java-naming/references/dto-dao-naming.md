# 对象后缀

按对象承担的职责判断，区分传输的数据、持久化的实体和执行数据访问的协作者。

| 后缀 | 适用职责 | 示例 |
| --- | --- | --- |
| `Dto` | 在接口、消息或跨层调用边界传输数据 | `OrderRequestDto`、`OrderResponseDto`、`PaymentCallbackDto` |
| `Dao` | 直接通过 MyBatis、JPA、`JdbcTemplate` 等访问数据库 | `OrderDao`、`PaymentRecordDao` |

普通方法参数、领域对象和数据库实体不因承载数据就加 `Dto`。仅编排多个数据访问调用的业务服务不加 `Dao`。

职责明确时可使用 `Dto` 或 `Dao`。项目已有 `DTO`、`DAO`、`Mapper` 等约定时沿用对应写法。

`VO`、`DO`、`PO`、`BO`、`POJO` 等后缀仅在用户明确指定或项目已有相应约定时使用，限于约定范围。仅询问是否采用时，结合对象职责和现有命名给出建议，不据此迁移已有类型。
