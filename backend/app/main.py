from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os
from .database.db import init_db
from .api.routes import router

app = FastAPI(title="EchoShelf Audiobook Platform", version="1.0.0")
cors_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()]
cors_origins.extend(["http://localhost:5173", "http://127.0.0.1:5173"])
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(cors_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)

@app.get("/")
def root():
    return {
        "name": "EchoShelf Audiobook Platform",
        "status": "running",
        "health": "/api/health",
        "documentation": "/docs",
        "frontend": "https://sarikondasreevaishnavi.github.io/TextToSpeech/",
    }

@app.on_event("startup")
def startup():
    init_db()
