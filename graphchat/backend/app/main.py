"""Web server: serves the chat page and the /chat endpoint."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import db, pipeline

PAGE = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


@asynccontextmanager
async def lifespan(app):
    yield
    db.close()


app = FastAPI(title="GraphChat", lifespan=lifespan)


class Question(BaseModel):
    # The pipeline enforces 300 characters; this only blocks huge requests
    question: str = Field(min_length=1, max_length=2000)
    session: str = Field(default="default", max_length=64)


@app.get("/")
def home():
    return FileResponse(PAGE)


@app.post("/chat")
def chat(body: Question):
    try:
        return pipeline.chat(body.question.strip(), session=body.session)
    except Exception:
        # Details go to the terminal, never to the user
        logging.exception("chat failed")
        return {"answer": "Something went wrong on the server. Please try again.",
                "sources": [], "cypher": None}