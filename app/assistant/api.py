"""HTTP contracts for the conversation assistant."""

import asyncio
from collections import OrderedDict
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from app.assistant.contracts import ChatRequest, ChatResponse
from app.assistant.gold_access import GOLD_DIR
from app.assistant.llm import check_provider
from app.assistant.rag import DEFAULT_INDEX
from app.assistant.service import answer
from app.config import Settings


router = APIRouter(prefix="/api/assistant", tags=["Assistant économique"])
_sessions: OrderedDict[str, list[dict]] = OrderedDict()
_session_contexts: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 100


@router.get("/status")
async def assistant_status(request: Request):
    settings: Settings = request.app.state.settings
    index = DEFAULT_INDEX if not settings.rag_index_path else Path(settings.rag_index_path)
    if not index.is_absolute():
        index = Path.cwd() / index
    llm_ok = await asyncio.to_thread(check_provider, settings)
    return {"llm_provider": settings.llm_provider, "llm_model": settings.llm_model,
            "llm_available": llm_ok, "rag_index_available": index.is_file(),
            "gold_snapshot_available": (GOLD_DIR / "fact_observation.csv").is_file(),
            "rag_corpus_policy": "data.gov.ma only", "session_storage": "process_memory"}


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, request: Request):
    settings: Settings = request.app.state.settings
    incoming = [turn.model_dump() for turn in body.history[-12:]]
    if not incoming and body.session_id in _sessions:
        incoming = _sessions[body.session_id][-12:]
    try:
        result = await answer(body.message, incoming, settings, body.simulation,
                             _session_contexts.get(body.session_id))
    except HTTPException:
        raise
    except Exception as error:
        # Do not return exception details, SQL, prompts or environment values to clients.
        raise HTTPException(503, f"Assistant momentanément indisponible ({type(error).__name__}).") from error
    memory_state = result.pop("memory_state", None)
    if memory_state:
        _session_contexts[body.session_id] = memory_state
        _session_contexts.move_to_end(body.session_id)
    conversation = incoming + [{"role": "user", "content": body.message},
                               {"role": "assistant", "content": result["answer"]}]
    _sessions[body.session_id] = conversation[-12:]
    _sessions.move_to_end(body.session_id)
    while len(_sessions) > MAX_SESSIONS:
        oldest, _ = _sessions.popitem(last=False)
        _session_contexts.pop(oldest, None)
    return result
