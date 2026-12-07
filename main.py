from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import STATIC_DIR
from backend.database import init_db
from backend.routers import accessibility, auth, dashboard, products, reports, sales, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite schema and seed data on startup."""
    init_db()
    yield


app = FastAPI(
    title="EDILGASS Dashboard API",
    description="Sistema de gestión comercial, ventas, clientes e inventario para EDILGASS.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(sales.router)
app.include_router(users.router)
app.include_router(products.router)
app.include_router(reports.router)
app.include_router(accessibility.router)


@app.get("/api/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "app": "EDILGASS"}


STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_frontend():
    """Serve the EDILGASS single-page application."""
    return FileResponse(str(STATIC_DIR / "index.html"))


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
