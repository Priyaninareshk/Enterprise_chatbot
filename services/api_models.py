from pydantic import BaseModel


class AskRequest(BaseModel):
    query: str
    role: str
    token: str


class Citation(BaseModel):
    source: str
    page: int | None = None
    chunk: int | None = None
    department: str | None = None


class AskDetailedResponse(BaseModel):
    answer: str
    citations: list[Citation]
    role: str
    cache_hit: bool
    latency_ms: int


class AskSimpleResponse(BaseModel):
    answer: str
