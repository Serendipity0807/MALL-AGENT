import logging
from collections.abc import AsyncIterator
from uuid import uuid4

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain_core.messages import AIMessageChunk
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field, UUID4

from src.agent.main_agent import create_mall_agent

router = APIRouter(prefix="/api/agent")
logger = logging.getLogger(__name__)
_chat_checkpointer = InMemorySaver()
_active_threads: set[str] = set()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    thread_id: UUID4 | None = None


@router.post("/chat", response_class=EventSourceResponse)
async def chat(body: ChatRequest) -> AsyncIterator[ServerSentEvent]:
    thread_id = str(body.thread_id or uuid4())
    if thread_id in _active_threads:
        yield ServerSentEvent(
            event="error",
            data={"message": "这个会话正在处理上一条消息，请稍后重试。"},
        )
        return

    _active_threads.add(thread_id)
    inputs = {"messages": [{"role": "user", "content": body.message}]}
    config = {"configurable": {"thread_id": thread_id}}

    try:
        agent = create_mall_agent(checkpointer=_chat_checkpointer)
        async for chunk, metadata in agent.astream(
            inputs,
            config=config,
            stream_mode="messages",
            version="v1",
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
        _active_threads.discard(thread_id)

    yield ServerSentEvent(
        event="done",
        data={"thread_id": thread_id, "interrupted": False},
    )