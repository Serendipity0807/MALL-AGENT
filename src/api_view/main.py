from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.store.sqlite.aio import AsyncSqliteStore

from src.api_view.api.chat import router as chat_router


CHAT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "chat_checkpoints.sqlite"
PREFERENCES_DB_PATH = CHAT_DB_PATH.with_name("shopping_preferences.sqlite")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    CHAT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with (
        AsyncSqliteSaver.from_conn_string(str(CHAT_DB_PATH)) as checkpointer,
        AsyncSqliteStore.from_conn_string(str(PREFERENCES_DB_PATH)) as store,
    ):
        await store.setup()
        app.state.chat_checkpointer = checkpointer
        app.state.preference_store = store
        yield


app = FastAPI(title="MALL-AGENT", lifespan=lifespan)
app.include_router(chat_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}