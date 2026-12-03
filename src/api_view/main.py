from fastapi import FastAPI

app = FastAPI(title="MALL-AGENT")

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}