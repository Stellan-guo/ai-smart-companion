import json
from datetime import datetime
from typing import Any
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from sqlalchemy import Integer, String, DateTime, select, update, delete
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles
import logging
import os
from openai import OpenAI
from pathlib import Path

# 加载 .env 配置
load_dotenv(override=True)
# 连接数据库  这里要用异步引擎
db_url = os.environ.get("AI_PARTNER_MYSQL")
if not db_url:
    raise RuntimeError("未读取到环境变量 AI_Partner_MySQL，请检查系统环境变量配置")
ai_partner = create_async_engine(db_url, echo=True)


# 定义父类模型
class Partner(DeclarativeBase):
    __abstract__ = True # 告诉SQLAlchemy这个是抽象父类  不要当成一张表
    # 三张表子类模型都要继承这个父类  我们可以把共有字段记录在这里
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='主键ID')
    pass

# 定义ai_message表的子类模型
class AiMessage(Partner):
    __tablename__ = "ai_message"
    session_id: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(String(500), nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    def __repr__(self) -> str:
        return \
            f"AiMessage(id={self.id}, session_id={self.session_id}, role={self.role},content={self.content}, create_time={self.create_time})"
# 定义ai_preset表的子类模型
class AiPreset(Partner):
    __tablename__ = "ai_preset"
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    nick_name: Mapped[str] = mapped_column(String(50), nullable=False)
    nature: Mapped[str] = mapped_column(String(500), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    def __repr__(self) -> str:
        return \
            f"AiPreset(id={self.id}, name={self.name}, nick_name={self.nick_name}, nature={self.nature}, sort_order={self.sort_order}, create_time={self.create_time})"
# 定义ai_session表的子类模型
class AiSession(Partner):
    __tablename__ = "ai_session"
    session_name: Mapped[str] = mapped_column(String(50), nullable=False)
    nick_name: Mapped[str] = mapped_column(String(50), nullable=False)
    nature: Mapped[str] = mapped_column(String(500), nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    update_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    def __repr__(self) -> str:
        return \
            f"AiSession(id={self.id}, session_name={self.session_name}, nick_name={self.nick_name}, nature={self.nature}, create_time={self.create_time}, update_time={self.update_time})"

# A创建I对话客户端
client = OpenAI(
    api_key=os.environ.get('DEEPSEEK_API_KEY'),
    base_url="https://api.deepseek.com",
)
app = FastAPI()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# 挂载css、js文件 为什么会请求这两个url？因为我们的html里面引入了这两个文件
# 浏览器发送的请求url：http://localhost:8080/static/style.css
# 浏览器发送的请求url：http://localhost:8080/static/app.js
# 将上述请求url挂载到本地目录  来本地找文件
app.mount("/static", StaticFiles(directory="static"), name="static")

# 定义个响应数据的pydantic模型
class ApiResponse(BaseModel):
    code: int = 200
    message: str = "操作成功"
    data: Any = None

# 定义接收新建会话请求参数的pydantic模型
class CreateChat(BaseModel):
    nick_name: str
    nature: str

class Chat(CreateChat):
    session_name: str
    message: str

# 创建SQLAlchemy工厂
sessions = async_sessionmaker(ai_partner)
# 给路径设置一个常量
DATA_PATH = "data/companion_presets.json"
# 用一个目录来存放文件 先判断这个目录是否存在 不存在则建一个目录
USER_DATA_PATH = "data/user_data"
# 判断这个目录是否存在 不存在则创建  后续我们将所有用户的文件存在这个目录里
if not os.path.isdir("data"):
    os.mkdir("data")
if not os.path.isdir(USER_DATA_PATH):
    os.mkdir(USER_DATA_PATH)

@app.get("/")
async def root():
    logging.info("开始响应前端界面 将html文件交给浏览器")
    # 我们可以传入相对路径
    return FileResponse("static/index.html")


@app.get("/api/presets", summary="获取伴侣预设列表", response_model=ApiResponse)
async def get_presets() -> ApiResponse:
    # 拿到会话对象
    async with sessions() as session:
        # 查询数据 select * from ai_preset
        # 不能在异步里面直接操作  只能等异步数据响应回来了才可以进行mappings，scalar等方法转换结果
        ls = await session.execute(
            select(AiPreset.id, AiPreset.name, AiPreset.nick_name, AiPreset.nature, AiPreset.sort_order)
        )
        # 本质是一个列表 直接排序
        ls = sorted(ls.mappings().all(), key=lambda item: item['sort_order'])
        # 这个返回值不是一个列表里面嵌套个字典  所以这里要做下类型转换
        return ApiResponse(code=200, message="伴侣列表获取成功", data=jsonable_encoder(ls))

# 格式化文件路径
def create_path(s: str) -> str:
    return USER_DATA_PATH + "/" + s + ".json"

# 获取当前时间  并格式化
def now_time() -> str:
    now = datetime.now()
    return now.strftime("%Y-%m-%d_%H-%M-%S")

# 定义创建会话的响应函数
@app.post("/api/sessions", summary="新建会话", response_model=ApiResponse)
async def create_chat(result: CreateChat) -> ApiResponse:
    logging.info(f"伴侣昵称: {result.nick_name}、伴侣性格: {result.nature}")
    new_time = now_time()
    async with sessions() as session:
        session.add(
            AiSession(session_name=new_time, nick_name=result.nick_name, nature=result.nature,
                      create_time=datetime.now(), update_time=datetime.now())
        )
        await session.commit()
        return ApiResponse(code=200, message="会话创建成功", data=new_time)

@app.post("/api/chat", summary="大模型的交互", response_model=ApiResponse)
async def chat(result:Chat) -> ApiResponse:
    logging.info(f"会话名称: {result.session_name}"
                 f" - 用户消息: {result.message}"
                 f" - 伴侣昵称: {result.nick_name}"
                 f" - 伴侣性格: {result.nature}")
    # 拿到session_name之后 先匹配session表  看一下是否有旧聊天记录
    async with sessions() as session:
        # 查询数据并封装
        session_id = await session.execute(
            select(AiSession.id).where(AiSession.session_name == result.session_name)
        )
        flag = False # 标识这个数据是否是新增 默认是不存在的
        # 将id转化为ROM对象 判断是否存在
        session_id = session_id.first()
        if session_id:
            flag = True
            # 先修改session里面的nick_name之类的配置信息
            await session.execute(
                update(AiSession).where(AiSession.session_name == result.session_name)
                .values(nick_name=result.nick_name, nature=result.nature, update_time=datetime.now())
            )
            # 存在则需要拿到这个id 去message匹配数据返回
            # session_id = session_id.scalar() # 解包 取出里面的数据
            # 这是row对象 不能调用scalars方法 应该直接调用里面的数据
            session_id = session_id[0]
            # 根据这个数据去message里面查 将多条数据封装进message
            message = await session.execute(
                select(AiMessage.role, AiMessage.content).where(AiMessage.session_id == session_id)
            )
            # 将这多条数据以字典的形式存储
            new_message = [{"role": "system", "content": f"你是一个{result.nature}"}]
            for data in message.mappings().all():
                new_message.append(dict(data))
            # 这个new_message就是message的标准上下文格式
            # 最后拼接用户上下文
            new_message.append({"role": "user", "content": result.message})
        else:
            # 如果没有上下文 直接创建message
            new_message = [{"role": "system", "content": f"你是一个{result.nature}"},
                           {"role": "user", "content": result.message}]
            # 如果没有数据 我们要新增session表
            session.add(
                AiSession(session_name=result.session_name, nick_name=result.nick_name, nature=result.nature,
                          create_time=datetime.now(), update_time=datetime.now())
            )
            # # 盲猜一手可能是新增之后没有提交
            # await session.commit()
            # 新增的话要记录一下session_id的值 方便我们插入数据到message
        # 查询数据并封装
        session_id = await session.execute(
            select(AiSession.id).where(AiSession.session_name == result.session_name)
        )
        print(new_message)
        # 存在则需要拿到这个id 去message匹配数据返回
        session_id = session_id.scalar() # 解包 取出里面的数据
        # 拿到message之后响应大模型
        response = client.chat.completions.create(
                       model="deepseek-flash",
                       messages=new_message,
                       stream=False,
                       reasoning_effort="high",
                       extra_body={"thinking": {"type": "disabled"}},
                   )
        # 响应回来的数据response.choices[0].message.content
        # 数据可以直接响应回去 但是响应之前 需要先存进数据库
        if session_id:
            if flag:
                # 如果这个数据之前有 直接增
                session.add(
                    AiMessage(
                        session_id=session_id,
                        role='user',
                        content=result.message,
                        create_time=datetime.now()
                    )
                )
                session.add(
                    AiMessage(session_id=session_id, role='assistant', content=response.choices[0].message.content, create_time=datetime.now())
                )
            else:
                # 如果没有就要新增两条数据 一个是user 一个是assistant
                session.add(
                    AiMessage(session_id=session_id, role='user', content=result.message, create_time=datetime.now())
                )
                session.add(
                    AiMessage(session_id=session_id, role='assistant', content=response.choices[0].message.content, create_time=datetime.now())
                )
        await session.commit()
        return ApiResponse(code=200, message="AI响应成功", data=response.choices[0].message.content)

@app.get("/api/sessions", summary="获取会话列表", response_model=ApiResponse)
async def get_sessions() -> ApiResponse:
    # 读取session表格里的数据 并封装成列表返回即可
    async with sessions() as session:
        # select session_name from ai_session
        ls = await session.execute(
            select(AiSession.session_name)
        )
    # 降序排序
    return ApiResponse(message="获取会话列表成功", data=sorted(ls.scalars().all(), reverse=True))

@app.get("/api/sessions/{session_name}", summary="获取指定对话信息", response_model=ApiResponse)
async def get_session(session_name: str) -> ApiResponse:
    # 根据获取到的session_name去session表中查id  根据id去message表中匹配数据并返回
    async with sessions() as session:
        # select id,session_name,nick_name,nature from ai_session where session_name = session_name
        result = await session.execute(
            select(AiSession.id, AiSession.nick_name, AiSession.nature
            ).where(AiSession.session_name == session_name)
        )
        session_data = result.mappings().one()
        # session_data = {'id': 13, 'nick_name': '小甜甜', 'nature': '活泼开朗的东北姑娘，说话直爽，爱唠嗑，带点大碴子味儿，特别热情暖心'}
        # 初步封装data数据
        data = {
            "nick_name": session_data["nick_name"],
            "nature": session_data["nature"],
            "session_name": session_name,
        }
        # 封装message并加入data即可
        # 根据这个id去message中匹配数据
        # select role,content from message where session_id = id
        result_message = await session.execute(
            select(AiMessage.role, AiMessage.content)
            .where(AiMessage.session_id == session_data["id"])
        )
        # 返回回来的数据封装成字典的形式 注意这是RowMapping对象 不是字典/JSON 直接返回会报错
        data["messages"] = [dict(i) for i in result_message.mappings()]
    return ApiResponse(message="获取会话信息成功", data=data)

@app.delete("/api/sessions/{session_name}", summary="删除会话", response_model=ApiResponse)
async def delete_session(session_name: str) -> ApiResponse:
    # 删除数据 会关联两个表 session和message  先删session表取出里面的id  根据id去删除message的数据
    async with sessions() as session:
        # 先拿到id
        session_id = await session.execute(
            select(AiSession.id).where(AiSession.session_name == session_name)
        )
        # 这个id是一个result对象 result对象套着一个Row对象 我们可以去壳
        session_id = session_id.scalars().one()
        # 删除两个表的数据
        await session.execute(
            delete(AiSession).where(AiSession.id == session_id)
        )
        await session.execute(
            delete(AiMessage).where(AiMessage.session_id == session_id)
        )
        # 提交
        await session.commit()
        # 返回数据
        return ApiResponse(code=200, message="会话删除成功", data=None)


    # target = create_path(session_name)  # 文件完整路径
    # os.remove(target)  # 删除文件
    # return ApiResponse(code=200, message="会话删除成功", data=None)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)


