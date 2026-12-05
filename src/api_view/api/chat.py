import logging
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain_core.messages import AIMessageChunk
from pydantic import BaseModel, Field, UUID4

from src.agent.main_agent import create_mall_agent
from src.integrations.mall_user import fetch_current_user_id
from src.agent.tools.preference_tools import ShoppingContext

router = APIRouter(prefix="/api/agent")
logger = logging.getLogger(__name__)
_active_threads: set[str] = set()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    thread_id: UUID4 | None = None


async def resolve_chat_user(request: Request) -> str | None:
    headers = request.headers.getlist("authorization")
    if not headers:
        return None
    if len(headers) != 1:
        raise HTTPException(status_code=401, detail="请提供一个 Bearer token。")

    parts = headers[0].split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=401, detail="请提供有效的 Bearer token。")

    token = parts[1]
    if not token.isascii() or not token.isprintable():
        raise HTTPException(status_code=401, detail="请提供有效的 Bearer token。")

    try:
        return await fetch_current_user_id(f"Bearer {token}")
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status in (401, 403):
            raise HTTPException(
                status_code=status, detail="商城登录身份校验失败。"
            ) from exc
        raise HTTPException(status_code=502, detail="商城身份服务返回异常。") from exc
    except (httpx.RequestError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail="商城身份服务暂时不可用。") from exc


@router.post("/chat", response_class=EventSourceResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    user_id: Annotated[str | None, Depends(resolve_chat_user)],
) -> AsyncIterator[ServerSentEvent]:
    thread_id = str(body.thread_id or uuid4())
    checkpoint_thread_id = (
        f"user:{user_id}:{thread_id}" if user_id is not None else thread_id
    )
    if checkpoint_thread_id in _active_threads:
        yield ServerSentEvent(
            event="error",
            data={"message": "这个会话正在处理上一条消息，请稍后重试。"},
        )
        return

    _active_threads.add(checkpoint_thread_id)
    inputs = {"messages": [{"role": "user", "content": body.message}]}
    config = {"configurable": {"thread_id": checkpoint_thread_id}}

    try:
        store = request.app.state.preference_store if user_id is not None else None
        context = ShoppingContext(user_id=user_id) if user_id is not None else None
        agent = create_mall_agent(
            checkpointer=request.app.state.chat_checkpointer,
            store=store,
            allow_preference_saves=False,
        )
        async for chunk, metadata in agent.astream(
            inputs,
            config=config,
            stream_mode="messages",
            version="v1",
            context=context,
        ):
            if metadata.get("langgraph_node") != "model":
                continue

            if isinstance(chunk, AIMessageChunk) and chunk.text:
                yield ServerSentEvent(
                    event="token",
                    data={"content": chunk.text, "source": "main"},
                )
    except Exception as exc:
        logger.error("Agent stream failed: %s", type(exc).__name__)
        yield ServerSentEvent(
            event="error",
            data={"message": "聊天请求执行失败，请稍后重试。"},
        )
        return
    finally:
        _active_threads.discard(checkpoint_thread_id)

    yield ServerSentEvent(
        event="done",
        data={"thread_id": thread_id, "interrupted": False},
    )
