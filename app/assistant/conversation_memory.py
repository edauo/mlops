"""Compact, explicit session memory for references in follow-up questions."""

from __future__ import annotations

import re


def resolve_follow_up(message: str, history: list[dict], memory_state: dict | None = None) -> tuple[str, dict]:
    normalized = message.casefold().strip()
    if not re.match(r"^(et|alors|dans ce cas|qu'en est-il|et en|et pour|quelles? sont tes sources)", normalized):
        return message, {}
    previous = next((item.get("content", "") for item in reversed(history)
                     if item.get("role") == "user"), "")
    memory_state = memory_state or {}
    if not previous:
        previous = memory_state.get("query", "")
    memory = {}
    year = re.search(r"\b(?:19|20)\d{2}\b", message)
    if year and previous:
        memory["period"] = year.group()
        prior_without_period = re.sub(r"\b(?:19|20)\d{2}\b", "", previous)
        return f"{prior_without_period} en {year.group()}", memory
    if re.search(r"\b(sources?|provenance|lien)\b", normalized):
        memory["operation"] = "source_lookup"
        if previous:
            memory["previous_question"] = previous
        return message, memory
    if previous:
        memory["previous_question"] = previous
        return f"{previous} {message}", memory
    return message, memory
