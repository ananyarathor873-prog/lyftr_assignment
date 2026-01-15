from fastapi import FastAPI
from fastapi import HTTPException
from pydantic import BaseModel, Field, validator
import re

from app.models import get_db


class Message(BaseModel):
    message_id: str = Field(..., min_length=1)
    from_: str = Field(..., alias="from")
    to: str
    ts: str
    text: str | None = Field(None, max_length=4096)

    @validator("from_", "to")
    def valid_phone(cls, v):
        if not re.match(r"^\+\d+$", v):
            raise ValueError("Invalid phone number")
        return v

    @validator("ts")
    def valid_ts(cls, v):
        if not v.endswith("Z"):
            raise ValueError("Timestamp must end with Z")
        return v
    @app.post("/webhook")
async def webhook(request: Request, x_signature: str = Header(None)):
    raw_body = await request.body()

    if not x_signature or not verify_signature(
        WEBHOOK_SECRET, raw_body, x_signature
    ):
        raise HTTPException(status_code=401, detail="invalid signature")

    data = await request.json()
    msg = Message(**data)   # 👈 validation used HERE

    insert_message({
        "message_id": msg.message_id,
        "from": msg.from_,
        "to": msg.to,
        "ts": msg.ts,
        "text": msg.text
    })

    return {"status": "ok"}


app = FastAPI()

@app.get("/")
def home():
    return {"message": "Backend is running 🚀"}
@app.get("/health/live")
def health_live():
    return {"status": "alive"}
@app.get("/health/ready")
def health_ready():
    if not WEBHOOK_SECRET:
        raise HTTPException(status_code=503)
    return {"status": "ready"}
@app.get("/messages")
def get_messages(limit: int = 50, offset: int = 0):
    conn = get_db()

    rows = conn.execute("""
        SELECT message_id,
               from_msisdn as "from",
               to_msisdn as "to",
               ts,
               text
        FROM messages
        ORDER BY ts ASC, message_id ASC
        LIMIT ? OFFSET ?
    """, (limit, offset)).fetchall()

    total = conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]

    conn.close()

    return {
        "data": [dict(r) for r in rows],
        "total": total,
        "limit": limit,
        "offset": offset
    }
@app.get("/stats")
def get_stats():
    conn = get_db()

    total = conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]

    senders = conn.execute("""
        SELECT from_msisdn, COUNT(*) as count
        FROM messages
        GROUP BY from_msisdn
        ORDER BY count DESC
        LIMIT 10
    """).fetchall()

    first_ts = conn.execute(
        "SELECT MIN(ts) FROM messages"
    ).fetchone()[0]

    last_ts = conn.execute(
        "SELECT MAX(ts) FROM messages"
    ).fetchone()[0]

    conn.close()

    return {
        "total_messages": total,
        "senders_count": len(senders),
        "messages_per_sender": [
            {"from": s[0], "count": s[1]} for s in senders
        ],
        "first_message_ts": first_ts,
        "last_message_ts": last_ts
    }
