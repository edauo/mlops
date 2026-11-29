"""LLM adapters: language generation only, never an economic data source."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import Settings


class LLMUnavailable(RuntimeError):
    pass


def generate(system: str, user: str, settings: Settings, timeout: float = 45) -> str:
    base = settings.llm_base_url.rstrip("/")
    if settings.llm_provider == "ollama":
        url = f"{base}/api/chat"
        payload = {"model": settings.llm_model, "stream": False,
                   "options": {"temperature": 0.1, "num_predict": 300},
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        headers = {"Content-Type": "application/json"}
    else:
        url = f"{base}/chat/completions"
        payload = {"model": settings.llm_model, "temperature": 0.2,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        headers = {"Content-Type": "application/json"}
        key = settings.llm_api_key.get_secret_value()
        if key:
            headers["Authorization"] = f"Bearer {key}"
    try:
        request = Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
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


def check_provider(settings: Settings, timeout: float = 1.5) -> bool:
    url = settings.llm_base_url.rstrip("/") + ("/api/tags" if settings.llm_provider == "ollama" else "/models")
    try:
        with urlopen(url, timeout=timeout) as response:
            return 200 <= response.status < 300
    except (HTTPError, URLError, TimeoutError, OSError):
        return False
