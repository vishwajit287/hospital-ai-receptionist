from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.config import settings
from app.agents.receptionist_agent import receptionist_agent

from contextlib import asynccontextmanager

from app.database.database import init_db
import app.database.models

from app.api.voice_routes import router as voice_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(voice_router)

class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=3000)


class ChatResponse(BaseModel):
    session_id: str
    response: str
    intent: str
    requires_human: bool


@app.get("/")
async def root():
    return {
        "message": "Hospital AI Receptionist is running"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": settings.app_name
    }


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    result = await receptionist_agent.process_message(
        session_id=request.session_id,
        message=request.message.strip()
    )

    return ChatResponse(
        session_id=request.session_id,
        response=result["response"],
        intent=result["intent"],
        requires_human=result["requires_human"]
    )