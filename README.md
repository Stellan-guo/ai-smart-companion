# AI 智能伴侣（ai-smart-companion）

一个基于 **FastAPI + MySQL + DeepSeek** 的 AI 聊天陪伴应用。用户可以从预设的"伴侣"人设（昵称 + 性格）中选择，创建多个独立会话，并进行带上下文的连续对话。前端为原生 HTML/CSS/JS，会话与消息数据持久化在 MySQL 数据库中。

## ✨ 功能特性

- 🎭 **伴侣预设**：内置 10 种人设（东北甜妹、温柔御姐、傲娇萝莉、霸道总裁等），从数据库读取并按 `sort_order` 排序展示
- 💬 **多会话管理**：新建会话、查看会话列表、加载历史消息、删除会话（同时删除关联消息）
- 🧠 **上下文对话**：根据会话历史拼接 `messages` 调用 DeepSeek 大模型，实现多轮对话，每轮问答自动入库
- 🎨 **界面主题**：支持多套页面背景配色切换并记住选择
- 🖥️ **Web 界面**：左侧控制面板 + 右侧聊天区域，静态资源由 FastAPI 统一托管
- 🔌 **RESTful API**：所有接口统一返回 `{ code, message, data }` 结构
- 🗄️ **SQLAlchemy 异步 ORM**：通过 `Depends` 依赖注入管理数据库会话，异常自动回滚

## 🛠️ 技术栈

| 类别 | 技术 |
| --- | --- |
| Web 框架 | FastAPI + Uvicorn |
| 大模型 | DeepSeek API（模型 `deepseek-flash`，通过 OpenAI SDK 调用） |
| 数据校验 | Pydantic |
| ORM / 数据库 | SQLAlchemy 2.x（异步）+ aiomysql / pymysql + MySQL |
| 配置管理 | python-dotenv |
| 前端 | 原生 HTML / CSS / JavaScript |
| 包管理 | uv |

## 📁 项目结构

```
ai-partner/
├── main.py              # FastAPI 应用入口：路由、数据模型、大模型调用
├── init_tables.sql      # 建库建表脚本及初始数据（预设、示例会话与消息）
├── pyproject.toml       # 项目依赖配置
├── uv.lock              # 依赖锁定文件
├── .env.example         # 环境变量模板
├── test_main.http       # 接口调试文件（HTTP Client）
├── static/
│   ├── index.html       # 前端页面
│   ├── style.css        # 页面样式
│   └── app.js           # 前端交互逻辑
└── data/                # 运行时自动创建的目录（当前版本已不再读写其中的文件）
```

## 🚀 快速开始

### 1. 环境要求

- Python >= 3.12
- [uv](https://github.com/astral-sh/uv)（推荐）或 pip
- MySQL 数据库（5.7+ / 8.x）
- 一个 DeepSeek API Key

### 2. 初始化数据库

在 MySQL 中执行 `init_tables.sql`，会创建 `ai_partner` 数据库、三张表以及内置的伴侣预设数据：

```bash
mysql -u root -p < init_tables.sql
```

### 3. 配置环境变量

复制 `.env.example` 为 `.env`，并填写自己的配置（程序启动时通过 `python-dotenv` 自动加载）：

| 环境变量 | 说明 | 示例 |
| --- | --- | --- |
| `AI_PARTNER_MYSQL` | MySQL 异步连接串（必填，缺失会启动报错） | `mysql+aiomysql://root:password@localhost:3306/ai_partner` |
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | `sk-xxxxxxxx` |

```dotenv
AI_PARTNER_MYSQL=mysql+aiomysql://your_user:your_password@localhost:3306/ai_partner
DEEPSEEK_API_KEY=your_deepseek_api_key
```

> `.env` 已在 `.gitignore` 中忽略，请勿提交到仓库。

### 4. 安装依赖

```bash
uv sync
```

### 5. 启动服务

```bash
uv run main.py
```

服务启动后访问：<http://127.0.0.1:8000>

## 📡 API 接口

所有接口返回统一格式：

```json
{
  "code": 200,
  "message": "操作成功",
  "data": null
}
```

| 方法 | 路径 | 说明 | 请求体 / 参数 |
| --- | --- | --- | --- |
| `GET` | `/` | 返回前端页面 | - |
| `GET` | `/api/presets` | 获取伴侣预设列表（按 `sort_order` 排序） | - |
| `POST` | `/api/sessions` | 新建会话 | `{ "nick_name": "小甜甜", "nature": "活泼开朗的东北姑娘" }` |
| `GET` | `/api/sessions` | 获取会话列表（按会话名降序） | - |
| `GET` | `/api/sessions/{session_name}` | 获取指定会话详情及消息记录 | 路径参数 `session_name` |
| `DELETE` | `/api/sessions/{session_name}` | 删除指定会话及其全部消息 | 路径参数 `session_name` |
| `POST` | `/api/chat` | 与大模型对话 | `{ "session_name": "...", "nick_name": "...", "nature": "...", "message": "你好" }` |

交互式接口文档：<http://127.0.0.1:8000/docs>

## 🗄️ 数据表

对应 `init_tables.sql` 与 `main.py` 中的 SQLAlchemy 模型（均含自增主键 `id`）：

- **`ai_preset`**：伴侣预设表 —— `name`（预设名称）、`nick_name`（昵称）、`nature`（性格描述）、`sort_order`（排序）、`create_time`
- **`ai_session`**：会话表 —— `session_name`（会话名称，格式 `YYYY-MM-DD_HH-MM-SS`）、`nick_name`、`nature`、`create_time`、`update_time`
- **`ai_message`**：消息表 —— `session_id`（关联 `ai_session.id`）、`role`（`user` / `assistant`）、`content`、`create_time`

## 📝 说明

- 新建会话时以当前时间作为 `session_name`（格式 `YYYY-MM-DD_HH-MM-SS`）。
- 对话时如果 `session_name` 在 `ai_session` 中已存在，会加载该会话的历史消息作为上下文；否则按传入的 `session_name` 新建会话记录。
- 每次对话会同时写入一条 `user` 消息和一条 `assistant` 消息。
- `test_main.http` 中的 `/hello/User` 是脚手架遗留示例，实际不存在该接口。
