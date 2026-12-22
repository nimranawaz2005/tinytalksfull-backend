from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.routers import gateway, dashboard, cry_analysis, resources
from app.core.db import connect_to_mongo, close_mongo_connection
from routes.auth import router as auth_router
from routes.children import router as children_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()

app = FastAPI(title="TinyTalks API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

static_dir = Path(__file__).resolve().parent.parent / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

app.include_router(auth_router, tags=["Auth"])
app.include_router(children_router, tags=["Children"])
app.include_router(gateway.router, prefix="/api/gateway", tags=["Module 1 - Gateway"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Module 2 - Dashboard"])
app.include_router(cry_analysis.router, prefix="/api/cry-analysis", tags=["Module 2 - Cry Analysis"])
app.include_router(resources.router, prefix="/api/resources", tags=["Module 2 - Resources"])

@app.get("/api/health")
async def health_check():
    return {"status": "ok", "service": "tinytalks-backend"}
