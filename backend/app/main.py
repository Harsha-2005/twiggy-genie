
from fastapi import FastAPI

from app.api.routes.catalogue import router as catalogue_router


app = FastAPI(
    title="Twiggy Genie API",
    description="Restaurant discovery and food catalogue services.",
    version="1.0.0",
)


@app.get("/health", tags=["Health"])
def healthz():
    return {"status": "ok"}


app.include_router(catalogue_router)
