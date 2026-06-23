"""Customer chat endpoint — runs the agent and streams its trace as Server-Sent Events.

The agent runs in a background task that pushes typed events into a queue; this handler
drains the queue and yields `data: {json}` SSE frames. Any unhandled error fails closed:
the run is escalated to human review (never auto-approved/denied) and an error event is sent.
"""

from __future__ import annotations

import asyncio
import json

import structlog
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.agent.graph import build_graph
from app.agent.state import AgentDeps
from app.config import get_settings
from app.data.models import Conversation, Message, RunStatus
from app.deps import DbDep
from app.llm.factory import get_llm
from app.schemas.chat import ChatRequest
from app.security.validation import clean_message, validate_email, validate_order_id, validate_zip
from app.services.trace import TraceService

router = APIRouter(prefix="/api", tags=["chat"])
log = structlog.get_logger("chat")


def _sse(event_type: str, data: dict) -> str:
    return "data: " + json.dumps({"type": event_type, "data": data}, default=str) + "\n\n"


@router.post("/chat")
async def chat(body: ChatRequest, request: Request, store=DbDep) -> StreamingResponse:
    settings = get_settings()
    message = clean_message(body.message, settings.max_message_chars)
    if not message:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Empty message")

    try:
        llm = get_llm()
    except Exception as exc:  # noqa: BLE001 - missing key / provider misconfig
        log.error("llm_unavailable", error=str(exc))
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "LLM is not configured (set GROQ_API_KEY).") from exc

    conv = await store.get_conversation(body.conversation_id) if body.conversation_id else None
    if conv is None:
        conv = await store.create_conversation(Conversation())
    await store.add_message(Message(conversation_id=conv.id, role="user", content=message))

    trace = TraceService(store)
    run = await trace.start_run(conv.id, message)

    hints = {
        "email": validate_email(body.email),
        "order_id": validate_order_id(body.order_id),
        "zip": validate_zip(body.zip),
    }

    queue: asyncio.Queue = asyncio.Queue()

    async def emit(event_type: str, data: dict) -> None:
        await queue.put((event_type, data))

    deps = AgentDeps(store=store, llm=llm, settings=settings, trace=trace, emit=emit)
    graph = build_graph(deps)
    initial_state = {
        "run_id": run.id, "conversation_id": conv.id, "raw_query": message,
        "client_hints": hints, "errors": [],
    }

    async def runner() -> None:
        try:
            await graph.ainvoke(initial_state)
        except Exception as exc:  # noqa: BLE001 - fail closed to human review
            log.error("agent_error", error=str(exc), run_id=run.id)
            await trace.add_error(run, "system", f"agent crashed: {exc}")
            try:
                fresh = await store.get_run(run.id)
                if fresh and fresh.status == RunStatus.RUNNING:
                    await trace.create_review(fresh, f"Unhandled error: {exc}")
                    await trace.finish(fresh, RunStatus.ESCALATED)
            except Exception:  # noqa: BLE001
                pass
            await queue.put(("error", {"message":
                             "Something went wrong; your request was escalated for review."}))
            await queue.put(("done", {"status": "ESCALATED"}))
        finally:
            await queue.put(None)

    async def event_stream():
        yield _sse("status", {"conversation_id": conv.id, "run_id": run.id, "node": "start"})
        task = asyncio.create_task(runner())
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                event_type, data = item
                yield _sse(event_type, data)
        finally:
            await task

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
