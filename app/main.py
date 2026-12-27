"""FastAPI SSE gateway + web UI for enterprise-l10n-qa-agents."""

from __future__ import annotations

import json
import os
import pathlib
import uuid
from collections.abc import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from shared.authenticated_httpx import create_authenticated_client
from shared.telemetry import configure_telemetry

configure_telemetry("enterprise-l10n-qa-app")

app = FastAPI(title="Enterprise L10n QA Multi-Agent Pipeline", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
)

ORCHESTRATOR_URL = os.environ.get("ORCHESTRATOR_SERVER_URL", "http://localhost:8004").rstrip("/")
STATIC_DIR = pathlib.Path(__file__).parent / "static"


class ChatRequest(BaseModel):
    prompt: str
    user_id: str = "demo-user"
    session_id: str | None = None


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "orchestrator_url": ORCHESTRATOR_URL}


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/fixture")
async def get_fixture() -> dict:
    p = pathlib.Path(__file__).parent.parent / "fixtures" / "sample_l10n_bundle.json"
    return json.loads(p.read_text(encoding="utf-8"))


@app.post("/api/chat_stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    try:
        async with create_authenticated_client(ORCHESTRATOR_URL) as c:
            resp = await c.get(f"{ORCHESTRATOR_URL}/list-apps")
            resp.raise_for_status()
            app_name = resp.json()[0]
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Orchestrator unreachable: {exc}") from exc

    session_id = req.session_id or str(uuid.uuid4())
    async with create_authenticated_client(ORCHESTRATOR_URL) as c:
        await c.post(f"{ORCHESTRATOR_URL}/apps/{app_name}/users/{req.user_id}/sessions/{session_id}", json={})

    payload = {
        "appName": app_name,
        "userId": req.user_id,
        "sessionId": session_id,
        "newMessage": {"role": "user", "parts": [{"text": req.prompt}]},
    }

    async def event_generator() -> AsyncGenerator[str, None]:
        async with (
            create_authenticated_client(ORCHESTRATOR_URL) as c,
            c.stream("POST", f"{ORCHESTRATOR_URL}/run_sse", json=payload) as resp,
        ):
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line:
                    yield f"{line}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
