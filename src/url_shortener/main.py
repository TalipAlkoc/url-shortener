from fastapi import FastAPI

from url_shortener.api.routes import router

app = FastAPI(title="URL Shortener")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(router)
