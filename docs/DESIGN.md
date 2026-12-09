# 个人记账本设计说明

## 系统结构

Flask 应用接收浏览器表单和筛选请求，负责输入校验、记录管理及服务端聚合查询。SQLAlchemy 将查询结果返回模板和 ECharts 页面。MySQL 保存分类及记账记录。单人版不需要登录，每一条数据属于当前本地账本。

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
```

`categories` 为分类表，收支类型为 `income` 或 `expense`。分类名称与类型的组合唯一。`entries` 保存金额、分类、发生日期、备注和维护时间。金额使用 `DECIMAL(12,2)`，引用分类的外键限制删除被使用中的分类。提交记录时后端校验分类类型与收入/支出一致。日期及分类/日期复合索引支持常用过滤条件。

## 过滤与统计逻辑

浏览器提交月份、分类、收支类型三个条件。后端将选中月份转成首日（含）和次月首日（不含），并把条件应用于明细、月度收入/支出汇总、饼图和折线图。近六个月柱图以选中月为末月，查询从该月前五个月首日至次月首日。前端不读取全部明细计算图表。三个图表与明细共用同一筛选状态。选中收入时，支出类图表返回空状态，收入柱仍显示。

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
