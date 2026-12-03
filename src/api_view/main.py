from fastapi import FastAPI
from src.api_view.api.chat import router as chat_router

app = FastAPI(title="MALL-AGENT")
app.include_router(chat_router)

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}