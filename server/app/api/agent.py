"""
Export Agent Routes.

POST /api/agent/run
  - Body: AgentRunRequest
  - Header `Accept: text/event-stream` atau query `?stream=true` → Server-Sent Events:
      event: status | tool_call | tool_result | final
  - Selain itu → JSON {plan, ai_metadata, events}
"""
import json
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.middleware import get_current_user
from app.rate_limit import AI_HEAVY_LIMIT, limiter
from app.services.export_agent import run_agent

logger = logging.getLogger(__name__)
router = APIRouter()


class AgentRunRequest(BaseModel):
    task: str = Field(..., min_length=3, max_length=1000, description="Permintaan bebas, mis. 'kopi gayo 2 ton ke Jerman'")
    product: Optional[str] = Field(None, max_length=200)
    destination: Optional[str] = Field(None, max_length=60, description="Kode negara (de) atau nama (Jerman)")
    quantity_kg: Optional[float] = Field(None, gt=0, le=10_000_000)
    owned_documents: Optional[List[str]] = Field(None, max_length=30)


def _sse(evt: dict) -> str:
    return f"event: {evt['event']}\ndata: {json.dumps(evt['data'], ensure_ascii=False, default=str)}\n\n"


@router.post("/run")
@limiter.limit(AI_HEAVY_LIMIT)
def run_export_agent(request: Request, req: AgentRunRequest, stream: bool = False,
                     current_user: dict = Depends(get_current_user)):
    """Jalankan Export Agent (loop function calling Gemini, maks 8 langkah)."""
    wants_stream = stream or "text/event-stream" in request.headers.get("accept", "")
    gen = run_agent(task=req.task, product=req.product, destination=req.destination,
                    quantity_kg=req.quantity_kg, owned_documents=req.owned_documents,
                    user_id=str(current_user.get("id")))

    if wants_stream:
        def event_stream():
            try:
                for evt in gen:
                    yield _sse(evt)
            except Exception as e:
                logger.exception(f"Export Agent stream error: {e}")
                yield _sse({"event": "error", "data": {"message": "Terjadi kesalahan pada agen. Silakan coba lagi."}})
        return StreamingResponse(event_stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    events, final = [], None
    for evt in gen:
        if evt["event"] == "final":
            final = evt["data"]
        else:
            events.append(evt)
    return {"plan": final["plan"], "ai_metadata": final["ai_metadata"],
            "next_best_action": final.get("next_best_action"), "events": events}
