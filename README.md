课程设计选题：题目三-个人记账本（收支管理 + 图表统计）

# 拾记 · 个人记账本

代码仓库：[GitHub](https://github.com/WlmM2123/sk3017-bookkeeping)

基于 Flask、MySQL、SQLAlchemy 和 ECharts 的个人记账应用，按收支总览、账目明细、月度预算、分类管理组织日常操作。支持收入与支出的新增、编辑、删除、自定义分类、组合筛选、三类统计图表和预算 80% 提醒。

## 环境要求

- Python 3.10 或更新版本
- MySQL 8.0 或兼容版本
- 浏览器可访问 ECharts CDN。当前图表库从 jsDelivr 加载

## 安装

在项目根目录打开 PowerShell：

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

编辑本地 `.env` 配置数据库连接和 Flask secret。不要把填有真实凭据的 `.env` 提交到仓库。

```dotenv
FLASK_SECRET_KEY=请替换为随机字符串
DATABASE_URL=mysql+pymysql://root:本机数据库密码@127.0.0.1:3306/sk3017_bookkeeping?charset=utf8mb4
```

应用未配置 secret 时会为当前运行进程生成随机值。需要稳定会话或部署时，应在 `.env` 中设置随机 `FLASK_SECRET_KEY`。

## 初始化数据库与样例数据

确认 MySQL 服务已启动，并确保 `root` 账号有权限创建数据库和表。首次运行时执行：

```powershell
flask --app app:create_app init-db
flask --app app:create_app seed-demo
```

`init-db` 创建配置的数据库表和分类。`seed-demo` 添加 60 条演示收支，覆盖当前月份及此前两个月，并为当前月建立 15,000 元的演示预算以展示提醒。重复执行不会重复插入演示记录或覆盖已有月预算。示例由项目脚本生成，不包含真实个人账单。

## 月度预算

进入“月度预算”页面，选择月份并输入大于零、最多两位小数的金额。每月单独保存一条总预算。系统按该月全部支出累计进度，支出**超过**预算 80% 时显示醒目提醒，超过 100% 时同时显示超额金额。修改预算只更新所选月份，不影响其他月份。预算统计不受明细分类筛选影响。

也可以由有权限的数据库账号执行 [database/schema.sql](database/schema.sql)，它会创建 `sk3017_bookkeeping` 数据库及预置分类。两种初始化方式选择一种即可。当前默认 seed 命令依据本地日期生成近期数据，应优先用它初始化可直接展示的图表数据。

## 启动

```powershell
flask --app app:create_app run --debug
```

浏览器打开 `http://127.0.0.1:5000/`。这是本地个人账本，不需要测试账号。导航提供独立的收支总览、账目明细、月度预算和分类管理页面。当前开发配置若未设置 `DATABASE_URL` 会使用应用实例目录中的 SQLite 文件，课程验收请按上述步骤配置 MySQL。

## 验收建议

1. 分别打开总览、明细、预算与分类页面。
2. 新增一笔收入或支出，在明细页编辑记录，再通过确认框删除记录。
3. 在分类页添加自定义收入和支出分类，按分类链接查看对应明细。
4. 在预算页设置测试月份预算，检查 79%、80%、81% 和超过 100% 的状态，再修改及清除预算。
5. 在明细页按月份、类型和分类组合筛选，并查看没有数据的月份。
6. 尝试无效预算、负金额、超过两位小数及无效日期，确认服务器拒绝输入。
7. 核对当月分类支出、六个月收支和每日支出的数据库聚合结果。

## 测试

项目包含 SQLite 隔离测试，不连接个人 MySQL 数据：

```powershell
pytest -q
```

## 项目结构

```text
app/                    Flask 页面、路由、模板、样式和图表
database/schema.sql     MySQL 表结构及预置分类
docs/                   设计说明、报告、过程日志与 AI 协作记录
tests/                  路由和输入边界测试
DEVELOPMENT_PLAN.md     经确认的开发方案
requirements.txt        Python 依赖
```

## 界面预览

桌面和移动视口截图位于 [screenshots/](screenshots/)，包括收支总览、账目明细、预算提醒、分类管理、记账表单和 ER 图，展示本机 MySQL 演示数据。
