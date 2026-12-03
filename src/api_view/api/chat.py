import logging
from collections.abc import AsyncIterator
from uuid import uuid4

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain_core.messages import AIMessageChunk
from pydantic import BaseModel, Field

from src.agent.main_agent import create_mall_agent

router = APIRouter(prefix="/api/agent")
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


@router.post("/chat", response_class=EventSourceResponse)
async def chat(body: ChatRequest) -> AsyncIterator[ServerSentEvent]:
    thread_id = str(uuid4())
    inputs = {"messages": [{"role": "user", "content": body.message}]}

    try:
        agent = create_mall_agent()

        async for chunk, metadata in agent.astream(
            inputs,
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

    yield ServerSentEvent(
        event="done",
        data={"thread_id": thread_id, "interrupted": False},
    )