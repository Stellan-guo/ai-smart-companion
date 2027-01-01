# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

AI 智能伴侣：FastAPI + MySQL + DeepSeek 的聊天陪伴应用。用户选择预设伴侣人设（昵称 + 性格），创建多个会话，进行带上下文的多轮对话；会话与消息持久化在 MySQL。后端全部集中在单文件 `main.py`，前端为 `static/` 下的原生 HTML/CSS/JS，无构建步骤。详细接口说明见 `README.md`。

## 常用命令

```bash
uv sync                      # 安装依赖（Python >= 3.12）
mysql -u root -p < init_tables.sql   # 初始化数据库、三张表及种子数据（脚本内的 CREATE TABLE 不带 IF NOT EXISTS，重复执行会报错）
uv run main.py               # 启动服务 http://127.0.0.1:8000 （接口文档 /docs）
```

- 项目没有配置测试，也没有 lint 配置；`.ruff_cache` 只是历史缓存。
- 必须在项目根目录启动：`StaticFiles(directory="static")`、`FileResponse("static/index.html")` 以及 `data/` 目录创建都使用相对当前工作目录的路径。

## 环境与配置

- 启动时 `load_dotenv(override=True)` 加载 `.env`（已 gitignore）。需要的变量：
  - `AI_PARTNER_MYSQL`：SQLAlchemy 异步连接串，如 `mysql+aiomysql://user:pwd@localhost:3306/ai_partner`；缺失会在导入 `main.py` 时直接 `RuntimeError`。
  - `DEEPSEEK_API_KEY`：传给 OpenAI SDK，`base_url="https://api.deepseek.com"`。
- 大模型调用在 `chat()` 内同步执行 `client.chat.completions.create(...)`，模型 `deepseek-flash`，`reasoning_effort="high"`，`extra_body={"thinking": {"type": "disabled"}}`。
- 异步引擎开启了 `echo=True`，运行时会打印全部 SQL。

## 架构要点（`main.py`）

- **数据模型**：`Partner(DeclarativeBase)` 抽象基类提供自增主键 `id`；三张表模型 `AiPreset`（`ai_preset` 预设）、`AiSession`（`ai_session` 会话）、`AiMessage`（`ai_message` 消息，`session_id` 关联 `ai_session.id`）。表之间没有数据库外键，删除会话时在代码里先删 `ai_session` 再按 id 删 `ai_message`。
- **数据库会话注入**：`get_session()` 是一个异步生成器依赖，yield 一个 `AsyncSession`，异常时 `rollback` 后重新抛出，`finally` 关闭。所有路由通过 `session: AsyncSession = Depends(get_session)` 获取会话。注意路由函数内部不能有同名变量遮蔽该参数（历史 bug 来源）。
- **统一响应**：所有 `/api/*` 接口用 Pydantic 模型 `ApiResponse(code=200, message, data)` 返回；SQLAlchemy `RowMapping` 结果不能直接序列化，需 `jsonable_encoder(...)` 或 `[dict(i) for i in ...mappings()]` 转换。
- **上下文对话流程**（`POST /api/chat`）：
  1. 按 `session_name` 查 `ai_session`。存在则更新 `nick_name`/`nature`/`update_time`，并按 `session_id` 查出全部历史消息拼成 `messages`（最前面是 system 消息 `你是一个{nature}`）；不存在则新建会话记录。
  2. 无论新旧会话都会重新按 `session_name` 查一次 `id`（新会话依赖 `session.execute` 的 autoflush 拿到 id），再在末尾追加当前 `user` 消息调用 DeepSeek。
  3. 将本轮 `user` 和 `assistant` 两条消息写入 `ai_message`，最后统一 `commit()`。
- **会话命名**：新建会话时用当前时间 `YYYY-MM-DD_HH-MM-SS` 作为 `session_name`（`now_time()`）；同一秒内重复创建会冲突（表上无唯一约束）。
- **前端**：`static/app.js` 以 `API_BASE_URL = '/api'` 调用接口，页面加载时先拉预设和会话列表，若无当前会话会自动新建；主题选择存于 `localStorage`（key `ai-companion-theme`）。
- **遗留代码**：`data/` 与 `data/user_data/` 在模块导入时自动创建，`DATA_PATH`、`USER_DATA_PATH`、`create_path()` 是旧版 JSON 文件存储的残留，当前已不再读写（`delete_session` 末尾有注释掉的旧实现）；`test_main.http` 中的 `/hello/User` 为脚手架遗留，接口不存在。
- **字段长度限制**：`ai_message.content`、`nick_name`、`nature` 均为 `varchar(500)`（MySQL 非严格模式下超长会被截断），新增功能时留意输入长度。
