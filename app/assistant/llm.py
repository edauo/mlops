"""LLM adapters: language generation only, never an economic data source."""

import json
from collections.abc import Iterator
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import Settings


class LLMUnavailable(RuntimeError):
    pass


def _request(system: str, user: str, settings: Settings, stream: bool) -> Request:
    """Requête de chat. Ollama : modèle gardé en mémoire (keep_alive) et réponse bornée (num_predict)."""
    base = settings.llm_base_url.rstrip("/")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    headers = {"Content-Type": "application/json"}
    if settings.llm_provider == "ollama":
        url = f"{base}/api/chat"
        payload = {"model": settings.llm_model, "stream": stream, "keep_alive": settings.llm_keep_alive,
                   "options": {"temperature": 0.1, "num_predict": settings.llm_num_predict},
                   "messages": messages}
    else:
        url = f"{base}/chat/completions"
        payload = {"model": settings.llm_model, "temperature": 0.2,
                   "stream": stream, "messages": messages}
        key = settings.llm_api_key.get_secret_value()
        if key:
            headers["Authorization"] = f"Bearer {key}"
    return Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)


def stream_generate(system: str, user: str, settings: Settings, timeout: float = 45) -> Iterator[str]:
    """Texte généré, morceau par morceau (Ollama : NDJSON ; compatible OpenAI : SSE).

    Lève ``LLMUnavailable`` en cas d'échec, y compris en cours de flux : l'appelant doit
    alors ignorer le texte partiel. Le texte complet reste à valider par l'appelant.
    """
    produced = False
    try:
        with urlopen(_request(system, user, settings, stream=True), timeout=timeout) as response:
            for raw in response:
                line = raw.decode("utf-8").strip()
                if not line:
                    continue
                if settings.llm_provider == "ollama":
                    event = json.loads(line)
                    if event.get("error"):
                        raise LLMUnavailable("Le fournisseur LLM a signalé une erreur.")
                    chunk = event.get("message", {}).get("content", "")
                    done = event.get("done", False)
                else:
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    event = json.loads(data)
                    choices = event.get("choices") or [{}]
                    chunk = (choices[0].get("delta") or {}).get("content") or ""
                    done = False
                if isinstance(chunk, str) and chunk:
                    produced = True
                    yield chunk
                if done:
                    break
    except LLMUnavailable:
        raise
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, IndexError, KeyError, AttributeError) as error:
        raise LLMUnavailable(f"Fournisseur LLM indisponible ({type(error).__name__}).") from error
    if not produced:
        raise LLMUnavailable("Le fournisseur LLM a renvoyé une réponse vide.")


def generate(system: str, user: str, settings: Settings, timeout: float = 45) -> str:
    try:
        request = _request(system, user, settings, stream=False)
        with urlopen(request, timeout=timeout) as response:
            result = json.load(response)
        if settings.llm_provider == "ollama":
            content = result.get("message", {}).get("content", "")
        else:
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise LLMUnavailable("Le fournisseur LLM a renvoyé une réponse vide.")
        return content.strip()
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, IndexError, KeyError) as error:
        raise LLMUnavailable(f"Fournisseur LLM indisponible ({type(error).__name__}).") from error


def check_provider(settings: Settings, timeout: float = 5) -> bool:
    """True only if the provider answers AND lists the configured model (a retired slug is down)."""
    url = settings.llm_base_url.rstrip("/") + ("/api/tags" if settings.llm_provider == "ollama" else "/models")
    try:
        headers = {}
        if settings.llm_provider == "openai_compatible":
            key = settings.llm_api_key.get_secret_value()
            if key:
                headers["Authorization"] = f"Bearer {key}"
        with urlopen(Request(url, headers=headers), timeout=timeout) as response:
            if not 200 <= response.status < 300:
                return False
            listing = json.load(response)
        if not isinstance(listing, dict):
            return False
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        return False
    if settings.llm_provider == "ollama":
        names = {entry.get("name") for entry in listing.get("models", []) if isinstance(entry, dict)}
        model = settings.llm_model
        return model in names or (":" not in model and f"{model}:latest" in names)
    ids = {entry.get("id") for entry in listing.get("data", []) if isinstance(entry, dict)}
    return settings.llm_model in ids
