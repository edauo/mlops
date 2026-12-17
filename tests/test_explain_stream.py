import asyncio
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app.assistant import chart_explainer, llm
from app.assistant.llm import LLMUnavailable
from app.config import Settings
from app.main import create_app
from tests.test_chart_explainer import body, rows

SERIES = [rows([10, 11, 12.5, 12, 13]), rows([4, 4.5, 5, 5.2, 5.9])]
GROUNDED = ["**En bref** Urbain passe ", "de 10 à 13 ", "entre 2015 et 2019."]


@pytest.fixture(autouse=True)
def empty_cache():
    chart_explainer._cache.clear()
    yield
    chart_explainer._cache.clear()


def settings():
    return Settings(_env_file=None, llm_provider="ollama", llm_model="qwen2.5:3b")


def collect(chunks_or_error, monkeypatch, request=None, raw=None):
    calls = []

    def fake_stream(system, user, config, timeout):
        calls.append(user)
        if isinstance(chunks_or_error, Exception):
            yield "**En bref** Urbain"
            raise chunks_or_error
        yield from chunks_or_error

    monkeypatch.setattr(chart_explainer, "stream_generate", fake_stream)

    async def run():
        return [json.loads(line) async for line in chart_explainer.explain_stream(
            request or body(), settings(), raw or SERIES)]

    return asyncio.run(run()), calls


def test_stream_sends_deterministic_first_then_validated_text_and_caches_it(monkeypatch):
    events, calls = collect(GROUNDED, monkeypatch)
    assert [event["type"] for event in events] == ["evidence", "delta", "delta", "delta", "final"]
    assert events[0]["deterministic"].startswith("**Résumé chiffré**")
    assert events[0]["stats"][0]["last"]["value"] == "13"
    final = events[-1]
    assert final["validated"] is True and final["provider"] == "ollama" and final["cached"] is False
    assert final["answer"] == "".join(GROUNDED).strip()
    again, calls_again = collect(["ne doit pas servir"], monkeypatch)
    assert [event["type"] for event in again] == ["evidence", "final"]
    assert again[-1]["cached"] is True and again[-1]["answer"] == final["answer"]
    assert calls_again == []


def test_stream_replaces_invented_figures_with_the_deterministic_text(monkeypatch):
    events, _ = collect(["**En bref** Urbain atteint 42 % ", "à cause de la crise."], monkeypatch)
    final = events[-1]
    assert final["validated"] is False and final["provider"] == "deterministic_fallback"
    assert final["answer"] == events[0]["deterministic"]
    assert any("chiffre" in warning for warning in final["warnings"])
    assert chart_explainer._cache == {}


def test_stream_failure_mid_way_falls_back(monkeypatch):
    events, _ = collect(LLMUnavailable("down"), monkeypatch)
    assert events[-1]["provider"] == "deterministic_fallback"
    assert any("indisponible" in warning for warning in events[-1]["warnings"])


def test_cache_key_depends_on_chart_period_focus_and_gold_version():
    base = chart_explainer.cache_key(body(), SERIES, settings())
    assert base == chart_explainer.cache_key(body(), SERIES, settings())
    other_focus = body().model_copy(update={"focus": "tendance"})
    assert chart_explainer.cache_key(other_focus, SERIES, settings()) != base
    other_period = body().model_copy(update={"start": "2016-01-01"})
    assert chart_explainer.cache_key(other_period, SERIES, settings()) != base
    republished = [rows([10, 11, 12.5, 12, 13.1]), SERIES[1]]
    assert chart_explainer.cache_key(body(), republished, settings()) != base


def test_stream_route_returns_ndjson(monkeypatch):
    async def fake_fetch(_settings, request):
        return SERIES[: len(request.series)]

    monkeypatch.setattr(chart_explainer, "fetch_series", fake_fetch)
    monkeypatch.setattr(chart_explainer, "stream_generate", lambda *args: iter(GROUNDED))
    client = TestClient(create_app(probe=lambda _: asyncio.sleep(0)))
    response = client.post("/api/assistant/explain-chart/stream", json={"title": "t", "series": [
        {"domain": "HCP_Chomage", "indicator": "k", "label": "Urbain"},
        {"domain": "HCP_Chomage", "indicator": "k", "label": "Rural"}]})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.text.splitlines() if line]
    assert events[0]["type"] == "evidence" and events[-1]["type"] == "final"
    assert events[-1]["validated"] is True


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_ollama_stream_parsing_and_options(monkeypatch):
    sent = []
    lines = [{"message": {"content": "Bon"}, "done": False}, {"message": {"content": "jour"}, "done": False},
             {"message": {"content": ""}, "done": True}]

    def fake_urlopen(request, timeout):
        sent.append(json.loads(request.data))
        return FakeResponse("\n".join(json.dumps(line) for line in lines).encode())

    monkeypatch.setattr(llm, "urlopen", fake_urlopen)
    assert "".join(llm.stream_generate("s", "u", settings())) == "Bonjour"
    assert sent[0]["stream"] is True and sent[0]["keep_alive"] == "30m"
    assert sent[0]["options"]["num_predict"] == 300


def test_openai_compatible_stream_parsing(monkeypatch):
    body_text = ('data: {"choices":[{"delta":{"content":"Bon"}}]}\n\n'
                 'data: {"choices":[{"delta":{"content":"jour"}}]}\n\ndata: [DONE]\n')
    monkeypatch.setattr(llm, "urlopen", lambda request, timeout: FakeResponse(body_text.encode()))
    config = Settings(_env_file=None, llm_provider="openai_compatible", llm_model="m")
    assert "".join(llm.stream_generate("s", "u", config)) == "Bonjour"


def test_empty_or_broken_stream_raises(monkeypatch):
    monkeypatch.setattr(llm, "urlopen", lambda request, timeout: FakeResponse(b""))
    with pytest.raises(LLMUnavailable):
        list(llm.stream_generate("s", "u", settings()))

    def refused(request, timeout):
        raise OSError("refused")

    monkeypatch.setattr(llm, "urlopen", refused)
    with pytest.raises(LLMUnavailable):
        list(llm.stream_generate("s", "u", settings()))


def ui_with_stream(monkeypatch, final):
    data = [{"starts_on": f"{2015 + i}-01-01", "value": 9.0 + i / 10, "category": "Urbain",
             "frequency": "annual", "unit": "%"} for i in range(6)]
    stream = [{"type": "evidence", "deterministic": "**Résumé chiffré** déterministe", "stats": [], "pairs": [],
               "snapshot": None, "sources": [], "warnings": [], "model": "m"},
              {"type": "delta", "text": "**En bref** "}, {"type": "delta", "text": "texte diffusé"}, final]

    def fake_urlopen(request, timeout):
        path = request.full_url.split("/api/")[-1].split("?")[0]
        if path == "assistant/explain-chart/stream":
            return io.BytesIO("\n".join(json.dumps(event) for event in stream).encode())
        result = {"gold/indicators": {"items": [{"indicator_key": "HCP_Chomage:Autre", "indicator": "Autre"}]},
                  "gold/observations": {"items": data, "has_more": False}}.get(path)
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py", default_timeout=20).run()
    ui.switch_page("views/chomage_detail.py").run()
    ui.button(key="explain-chart-unemployment-button").click().run()
    assert not ui.exception
    return " ".join(item.value for item in ui.markdown)


def test_ui_keeps_only_the_validated_final_text(monkeypatch):
    page = ui_with_stream(monkeypatch, {"type": "final", "answer": "**En bref** texte diffusé", "provider": "ollama",
                                        "model": "m", "validated": True, "cached": False, "warnings": []})
    assert "**En bref** texte diffusé" in page and "déterministe" not in page


def test_ui_shows_deterministic_text_when_validation_fails(monkeypatch):
    page = ui_with_stream(monkeypatch, {"type": "final", "answer": "**Résumé chiffré** déterministe",
                                        "provider": "deterministic_fallback", "model": "m", "validated": False,
                                        "cached": False, "warnings": ["Un chiffre généré n'était pas dans les données."]})
    assert "**Résumé chiffré** déterministe" in page and "texte diffusé" not in page


def test_compose_offers_a_local_ollama_service():
    import yaml

    compose = yaml.safe_load((Path(__file__).resolve().parents[1] / "docker-compose.yml").read_text(encoding="utf-8"))
    ollama = compose["services"]["ollama"]
    assert ollama["profiles"] == ["ollama"] and "ollama" in compose["volumes"]
    assert ollama["ports"][0].startswith("127.0.0.1:")
    backend = compose["services"]["backend"]["environment"]
    assert "MEI_LLM_KEEP_ALIVE" in backend and "MEI_LLM_NUM_PREDICT" in backend


def test_truncated_answers_end_on_a_complete_sentence(monkeypatch):
    text = chart_explainer.complete_sentences("Première phrase complète. Deuxième phrase aussi. Une troisième coup")
    assert text == "Première phrase complète. Deuxième phrase aussi."
    assert chart_explainer.complete_sentences("Texte fini.") == "Texte fini."
    events, _ = collect(["**En bref** Urbain passe de 10 à 13 entre 2015 et 2019. ", "Ensuite il"], monkeypatch)
    assert events[-1]["answer"].endswith("2019.") and events[-1]["validated"] is True


def test_echoed_heading_list_is_removed():
    text = chart_explainer.complete_sentences("**En bref**, **Ce qui ressort**, **À ne pas conclure**.\nLe taux monte.")
    assert text == "Le taux monte."
    assert chart_explainer.complete_sentences("**En bref** Le taux monte.") == "**En bref** Le taux monte."
