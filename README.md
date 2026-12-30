# AI 智能伴侣（ai-smart-companion）

一个基于 **FastAPI + DeepSeek** 的 AI 聊天陪伴应用。用户可以选择预设的"伴侣"人设（昵称 + 性格），创建多个独立会话，并进行带上下文的连续对话。前端为原生 HTML/CSS/JS，会话数据以 JSON 文件形式保存在本地。

## ✨ 功能特性

- 🎭 **伴侣预设**：内置多种人设（东北甜妹、温柔御姐、傲娇萝莉、霸道总裁等），支持按 `sort_order` 排序展示
- 💬 **多会话管理**：新建会话、查看会话列表、查看历史消息、删除会话
- 🧠 **上下文对话**：基于会话历史拼接 `messages` 调用 DeepSeek 大模型，实现多轮对话
- 🖥️ **Web 界面**：左侧控制面板 + 右侧聊天区域，静态资源由 FastAPI 统一托管
- 🔌 **RESTful API**：所有接口统一返回 `{ code, message, data }` 结构
- 🗄️ **SQLAlchemy 模型**：定义了 `ai_message`、`ai_preset`、`ai_session` 三张表模型（异步引擎），便于后续扩展为 MySQL 存储

## 🛠️ 技术栈

| 类别 | 技术 |
| --- | --- |
| Web 框架 | FastAPI + Uvicorn |
| 大模型 | DeepSeek API（OpenAI SDK 兼容调用） |
| 数据校验 | Pydantic |
| ORM / 数据库 | SQLAlchemy（异步）+ aiomysql / pymysql |
| 前端 | 原生 HTML / CSS / JavaScript |
| 包管理 | uv |

## 📁 项目结构

```
test1/
├── main.py                        # FastAPI 应用入口：路由、数据模型、大模型调用
├── pyproject.toml                 # 项目依赖配置
├── uv.lock                        # 依赖锁定文件
├── test_main.http                 # 接口调试文件（HTTP Client）
├── data/
│   ├── companion_presets.json     # 伴侣预设数据
│   └── user_data/                 # 用户会话 JSON 文件（运行时自动创建）
└── static/
    ├── index.html                 # 前端页面
    ├── style.css                  # 页面样式
    └── app.js                     # 前端交互逻辑
```

## 🚀 快速开始

### 1. 环境要求

- Python >= 3.12
- [uv](https://github.com/astral-sh/uv)（推荐）或 pip
- 一个 DeepSeek API Key
- MySQL 数据库连接串（用于初始化异步引擎，格式如 `mysql+aiomysql://user:password@localhost:3306/ai_partner`）

### 2. 配置环境变量

项目启动前需设置以下系统环境变量（敏感信息不要写入代码）：

| 环境变量 | 说明 | 示例 |
| --- | --- | --- |
| `AI_Partner_MySQL` | MySQL 异步连接串（必填，否则启动报错） | `mysql+aiomysql://root:password@localhost:3306/ai_partner` |
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | `sk-xxxxxxxx` |

Windows 示例（PowerShell）：

```powershell
$env:AI_Partner_MySQL = "mysql+aiomysql://root:password@localhost:3306/ai_partner"
$env:DEEPSEEK_API_KEY = "sk-xxxxxxxx"
```

或使用 `.env` 文件（需自行加载，`.env` 已在 `.gitignore` 中忽略）。

### 3. 安装依赖

```bash
uv sync
```

### 4. 启动服务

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
| `GET` | `/api/sessions` | 获取会话列表（会话名列表） | - |
| `GET` | `/api/sessions/{session_name}` | 获取指定会话详情及消息记录 | 路径参数 `session_name` |
| `DELETE` | `/api/sessions/{session_name}` | 删除指定会话 | 路径参数 `session_name` |
| `POST` | `/api/chat` | 与大模型对话 | `{ "session_name": "...", "nick_name": "...", "nature": "...", "message": "你好" }` |

交互式接口文档：<http://127.0.0.1:8000/docs>

## 🗄️ 数据模型

`main.py` 中定义了以下 SQLAlchemy 模型（继承自公共基类 `Partner`，含自增主键 `id`）：

- **`ai_message`**：`session_id`、`role`、`content`、`create_time`
- **`ai_preset`**：`name`、`nick_name`、`nature`、`sort_order`、`create_time`
- **`ai_session`**：`session_name`、`nick_name`、`nature`、`create_time`、`update_time`

> 当前版本会话与预设数据实际通过 `data/` 目录下的 JSON 文件读写，数据库模型为后续迁移 MySQL 预留。

## 📝 说明

- 会话文件保存在 `data/user_data/` 下，文件名为创建时间（格式 `YYYY-MM-DD_HH-MM-SS.json`）。
- 首次运行会自动创建 `data/user_data/` 目录。
- 请勿将 `.env`、API Key、数据库密码等敏感信息提交到仓库。
