from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.database import engine, Base
from app.routers import files
import os

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./app/uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Database tables created")
    yield
    await engine.close()
    print("Database connection closed")

app = FastAPI(
    title="File Server API",
    description="API for file upload and download server",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(files.router)

@app.get("/")
async def root():
    return {
        "message": "File Server API is running",
        "status": "running",
        "database": "connected"
    }

@app.get("/health")
async def health():
    return {
        "status": "running"
    }