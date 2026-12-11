"""Ask AI: short answers about a scanned product. Conversations are stored in the chat_messages table."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import database as db
from app.security import get_current_user
from app.services import assistant_service

router = APIRouter(prefix="/api/assistant", tags=["Ask AI"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    scanId: Optional[str] = None


@router.post("/chat")
async def chat(body: ChatIn, user: dict = Depends(get_current_user)):
    report = None
    if body.scanId:
        report = db.get_scan(body.scanId, user["id"])
        if not report:
            raise HTTPException(404, "Scan not found.")
    history = db.get_chat_messages(user["id"], body.scanId, limit=6)
    result = await assistant_service.answer(body.message.strip(), user, report, history)
    db.add_chat_message(user["id"], body.scanId, "user", body.message.strip())
    db.add_chat_message(user["id"], body.scanId, "assistant", result["reply"])
    return result


@router.get("/history")
def chat_history(scanId: Optional[str] = None, user: dict = Depends(get_current_user)):
    return db.get_chat_messages(user["id"], scanId, limit=30)
