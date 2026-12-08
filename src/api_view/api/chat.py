import logging
import httpx

from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Annotated, Literal
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain_core.messages import AIMessageChunk
from pydantic import BaseModel, Field, UUID4
from langgraph.types import Command

from src.agent.main_agent import create_mall_agent
from src.agent.tools.cart_tools import make_read_cart_tool, make_add_cart_tool
from src.agent.tools.preference_tools import ShoppingContext
from src.integrations.mall_user import fetch_current_user_id

router = APIRouter(prefix="/api/agent")
logger = logging.getLogger(__name__)
_active_threads: set[str] = set()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    thread_id: UUID4 | None = None

class ApprovalRequest(BaseModel):
    thread_id: UUID4
    interrupt_id: str = Field(min_length=1, max_length=128)
    decision: Literal["approve", "reject"]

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

    authorization = f"Bearer {token}"
    try:
        user_id = await fetch_current_user_id(authorization)
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status in (401, 403):
            raise HTTPException(
                status_code=status, detail="商城登录身份校验失败。"
            ) from exc
        raise HTTPException(status_code=502, detail="商城身份服务返回异常。") from exc
    except (httpx.RequestError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail="商城身份服务暂时不可用。") from exc

    request.state.mall_authorization = authorization
    return user_id


async def require_chat_user(
    user_id: Annotated[str | None, Depends(resolve_chat_user)],
) -> str:
    if user_id is None:
        raise HTTPException(status_code=401, detail="请先登录商城。")
    return user_id


@router.post("/chat", response_class=EventSourceResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    user_id: Annotated[str | None, Depends(resolve_chat_user)],
) -> AsyncIterator[ServerSentEvent]:
    async with aclosing(_stream_chat(body, request, user_id)) as events:
        async for event in events:
            yield event


@router.post("/chat/approval", response_class=EventSourceResponse)
async def chat_approval(
    body: ApprovalRequest,
    request: Request,
    user_id: Annotated[str, Depends(require_chat_user)],
) -> AsyncIterator[ServerSentEvent]:
    async with aclosing(_stream_chat(body, request, user_id)) as events:
        async for event in events:
            yield event

def has_comparison_task(update: dict) -> bool:
    model_update = update.get("model")
    if not isinstance(model_update, dict):
        return False

    for message in model_update.get("messages", []) or []:
        for call in getattr(message, "tool_calls", []):
            if (
                call["name"] == "task"
                and call["args"].get("subagent_type") == "product-comparison"
            ):
                return True
    return False

async def _stream_chat(
    body: ChatRequest | ApprovalRequest,
    request: Request,
    user_id: str | None,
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
    config = {"configurable": {"thread_id": checkpoint_thread_id}}

    try:
        store = request.app.state.preference_store if user_id is not None else None
        context = ShoppingContext(user_id=user_id) if user_id is not None else None
        read_cart_tool = add_cart_tool = None
        if user_id is not None:
            authorization = request.state.mall_authorization
            read_cart_tool = make_read_cart_tool(authorization)
            add_cart_tool = make_add_cart_tool(authorization)
        agent = create_mall_agent(
            checkpointer=request.app.state.chat_checkpointer,
            store=store,
            allow_preference_saves=user_id is not None,
            read_cart_tool=read_cart_tool,
            add_cart_tool=add_cart_tool,
        )
        pending = (
            (await agent.aget_state(config)).interrupts if user_id is not None else ()
        )

        if isinstance(body, ApprovalRequest):
            current = next(
                (item for item in pending if item.id == body.interrupt_id), None
            )
            if current is None:
                yield ServerSentEvent(
                    event="error",
                    data={"message": "这项审批已处理或不存在。"},
                )
                return

            actions = current.value["action_requests"]
            if body.decision == "approve" and len(actions) != 1:
                yield ServerSentEvent(
                    event="error",
                    data={"message": "请拒绝这批请求，再发起一次单项操作。"},
                )
                return

            decisions = [{"type": body.decision} for _ in actions]
            inputs = Command(resume={current.id: {"decisions": decisions}})
        elif pending:
            inputs = None
        else:
            inputs = {"messages": [{"role": "user", "content": body.message}]}

        if inputs is not None:
            async with aclosing(
                    agent.astream(
                        inputs,
                        config=config,
                        stream_mode=["messages", "updates"],
                        version="v2",
                        context=context,
                    )
            ) as chunks:
                async for part in chunks:
                    if part["ns"]:
                        continue

                    if part["type"] == "updates":
                        if has_comparison_task(part["data"]):
                            yield ServerSentEvent(
                                event="progress",
                                data={"message": "已委派给商品对比助手，正在查询和比较。"},
                            )
                        continue

                    if part["type"] == "messages":
                        chunk, metadata = part["data"]
                        if metadata.get("langgraph_node") != "model":
                            continue
                        if isinstance(chunk, AIMessageChunk) and chunk.text:
                            yield ServerSentEvent(
                                event="token",
                                data={"content": chunk.text, "source": "main"},
                            )
            if user_id is not None:
                pending = (await agent.aget_state(config)).interrupts

        for item in pending:
            yield ServerSentEvent(
                event="approval_required",
                data={
                    "thread_id": thread_id,
                    "interrupt_id": item.id,
                    "action_requests": item.value["action_requests"],
                },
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
        data={"thread_id": thread_id, "interrupted": bool(pending)},
    )
