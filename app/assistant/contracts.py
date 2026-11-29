from typing import Literal

from pydantic import BaseModel, Field

from app.finance import ScenarioRequest


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)
    simulation: ScenarioRequest | None = None


class SourceReference(BaseModel):
    label: str
    url: str
    resource_url: str
    period: str | None = None
    locator: str | None = None
    version: str | None = None
    sha256: str | None = None
    origin: Literal["postgresql", "dvc_official_snapshot"] | None = None


class ChatResponse(BaseModel):
    answer: str
    intent: str
    provider: str
    model: str
    tool: str | None = None
    tool_result: dict | list | None = None
    sources: list[SourceReference] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
