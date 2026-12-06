"""Compatibility facade for deterministic query understanding."""

from app.assistant.query_understanding import detect_intent


def route_intent(message: str, history: list[dict] | None = None) -> str:
    return detect_intent(message, history)
