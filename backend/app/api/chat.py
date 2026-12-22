import json
import secrets

from anyio import to_thread
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..agent.genie import run_turn
from ..agent.state import ConversationState
from ..db import DB, session_scope
from ..models import ChatMessage, Conversation, User
from ..services.suggestions import suggestions
from .deps import current_user

router = APIRouter(prefix="/api")


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    stream: bool = True


def _load_conversation(user_id: int, conversation_id: str | None) -> tuple[str, dict]:
    with session_scope() as s:
        conv = s.get(Conversation, conversation_id) if conversation_id else None
        if conv is not None and conv.user_id != user_id:
            conv = None
        if conv is None:
            conv = Conversation(id="cv_" + secrets.token_hex(8), user_id=user_id, state={})
            s.add(conv)
            s.flush()
        return conv.id, dict(conv.state or {})


def _save(conversation_id: str, state: dict, user_text: str, reply: str, events: list[dict]) -> None:
    with session_scope() as s:
        conv = s.get(Conversation, conversation_id)
        conv.state = state
        s.add(ChatMessage(conversation_id=conversation_id, role="user", content=user_text, events=[]))
        s.add(ChatMessage(conversation_id=conversation_id, role="assistant", content=reply, events=events))


async def _turn_events(user_id: int, body: ChatIn):
    conversation_id, raw_state = await to_thread.run_sync(_load_conversation, user_id, body.conversation_id)
    state = ConversationState.load(raw_state)
    yield {"type": "conversation", "conversation_id": conversation_id}
    kept: list[dict] = []
    reply = ""
    async for event in run_turn(user_id, state, body.message):
        if event["type"] == "text":
            reply += event["delta"]
        else:
            kept.append(event)
        yield event
    await to_thread.run_sync(_save, conversation_id, state.dump(), body.message, reply, kept)


@router.post("/chat")
async def chat(*, body: ChatIn, user: User = Depends(current_user)):
    if not body.stream:
        events = [e async for e in _turn_events(user.id, body)]
        reply = "".join(e["delta"] for e in events if e["type"] == "text")
        return {"conversation_id": events[0]["conversation_id"], "reply": reply, "events": events}

    async def sse():
        try:
            async for event in _turn_events(user.id, body):
                yield f"data: {json.dumps(event, default=str, ensure_ascii=False)}\n\n"
        except Exception as exc:  # surface the failure to the client instead of a dropped stream
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)[:200]})}\n\n"
            raise

    return StreamingResponse(
        sse(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@router.get("/chat/{conversation_id}")
def history(*, conversation_id: str, user: User = Depends(current_user), db: DB):
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = db.scalars(
        select(ChatMessage).where(ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.id)
    ).all()
    return {
        "conversation_id": conv.id,
        "awaiting": (conv.state or {}).get("awaiting"),
        "messages": [{"role": m.role, "content": m.content, "events": m.events, "at": m.created_at} for m in msgs],
    }


@router.get("/suggestions")
async def get_suggestions(*, user: User = Depends(current_user)):
    city = await to_thread.run_sync(_city, user.id)
    return await suggestions(city)


def _city(user_id: int) -> str:
    with session_scope() as s:
        return s.get(User, user_id).profile.city
