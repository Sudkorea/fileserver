from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.database import engine, Base
from app.routers import files
from app.firebase import initialize_firebase
import os

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./app/uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_firebase()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Database tables created")
    yield
    print("Database connection closed")

app = FastAPI(
    title="File Server API",
    description="API for file upload and download server with Firebase, chunked upload and download",
    version="2.2.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://frontend:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(files.router)

@app.get("/")
async def root():
    return {
        "message": "File Server API is running with Firebase",
        "status": "running",
        "database": "connected",
        "auth" : "firebase"
    }

@app.get("/health")
async def health():
    return {
        "status": "running"
    }