# 个人记账本设计说明

## 系统结构

Flask 按业务页面处理请求。收支总览展示汇总和图表，账目明细处理筛选与流水维护，月度预算处理预算设置和进度，分类管理处理自定义分类。SQLAlchemy 将结果返回模板和 ECharts。MySQL 保存分类、流水和月度预算。当前单人版本地使用，不含登录及多用户数据隔离。

```mermaid
flowchart LR
  Browser[浏览器页面与 ECharts] --> Routes[Flask 路由与输入校验]
  Routes --> ORM[SQLAlchemy 参数化查询]
  ORM --> Database[(MySQL)]
  Database --> ORM
  ORM --> Routes
  Routes --> Browser
```

## ER 关系与表结构

```mermaid
erDiagram
  CATEGORIES ||--o{ ENTRIES : classifies
  CATEGORIES {
    int id PK
    varchar name
    varchar entry_type
    datetime created_at
  }
  ENTRIES {
    int id PK
    decimal amount
    int category_id FK
    date occurred_on
    varchar note
    datetime created_at
    datetime updated_at
  }
  MONTHLY_BUDGETS {
    int id PK
    char month UK
    decimal amount
    datetime created_at
    datetime updated_at
  }
```

`categories` 为分类表，收支类型为 `income` 或 `expense`。分类名称与类型的组合唯一。`entries` 保存金额、分类、发生日期、备注和维护时间。金额使用 `DECIMAL(12,2)`，引用分类的外键限制删除被使用中的分类。提交记录时后端校验分类类型与收入/支出一致。日期及分类/日期复合索引支持常用过滤条件。

`monthly_budgets` 按 `YYYY-MM` 唯一保存每月预算，金额必须大于零。支出进度按该月流水实时聚合，不复制到预算表。支出超过预算 80% 时提醒，超过 100% 时显示超额金额。保存预算使用数据库 upsert，避免并发请求创建重复月份记录。

## 应用页面与请求职责

| 页面 | 路由 | 主要职责 |
|---|---|---|
| 收支总览 | `/` | 月度摘要、三类统计图表和已设置预算的用量摘要 |
| 账目明细 | `/entries` | 月份/类型/分类组合筛选，分页查看、新增、编辑和删除流水 |
| 月度预算 | `/budgets` | 按月份设置、更新、查看和清除预算 |
| 分类管理 | `/categories` | 按收支类型查看分类及使用数，添加自定义分类并跳转至分类明细 |

表单由 `/entries/new`、`/entries/<id>/edit` 提供。POST 请求分别处理流水删除、分类新增、预算保存/更新和预算清除。所有写操作启用 CSRF 保护。

## 过滤与统计逻辑

明细和总览接收月份、分类、收支类型三个条件。后端将月份转成首日（含）和次月首日（不含），用于明细、收支汇总、饼图和折线图。近六个月柱图以选中月为末月，查询从该月前五个月首日至次月首日。前端不读取全部明细计算图表。总览三图与明细共用筛选状态。预算页按月份管理月度预算，不受分类筛选影响。选中收入时，支出图显示空状态，收入柱仍显示。

提醒阈值按严格大于 80% 判断。支出等于预算 80% 时显示用量但不告警，超过 80% 后告警，超过 100% 时显示超额金额。预算总览使用当月全部支出，分类和类型筛选不改变预算进度。

分类饼图聚合 SQL 的核心形态为：

```sql
SELECT c.name, SUM(e.amount) AS total
FROM entries AS e
JOIN categories AS c ON c.id = e.category_id
WHERE c.entry_type = 'expense'
  AND e.occurred_on >= :month_start
  AND e.occurred_on < :next_month
GROUP BY c.id, c.name;
```

近六个月柱图按 `YEAR(occurred_on)`、`MONTH(occurred_on)` 与类型分组。每日折线图按 `occurred_on` 分组。后端补齐无记录的月份和日期并传递明确的空数据标记，避免浏览器把全月零值误判为有记录。

## 关键流程

```mermaid
flowchart TD
  A[选择月份/类型/分类] --> B[服务端校验筛选参数]
  B --> C[限定日期范围并构造 SQL]
  C --> D[数据库返回明细与 GROUP BY 汇总]
  D --> E[补齐空月份与每日零值]
  E --> F[渲染明细、汇总卡片与三张图]
  G[提交新增或编辑表单] --> H[校验金额、日期和分类类型]
  H -->|有效| I[写入数据库]
  I --> B
  H -->|无效| J[显示字段错误并保留表单]
```
