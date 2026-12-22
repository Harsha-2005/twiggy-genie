from fastapi import FastAPI

app = FastAPI(title="Twiggy API")


@app.get("/health")
def healthz():
    return {"status": "ok"}