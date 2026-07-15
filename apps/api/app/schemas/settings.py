from pydantic import BaseModel


class WorkspaceSettingsOut(BaseModel):
    llm_provider: str
    chat_model: str
    embedding_model: str
    mock_llm: bool
    max_retries: int
    memory_window: int


class WorkspaceSettingsUpdate(BaseModel):
    llm_provider: str | None = None
    chat_model: str | None = None
    embedding_model: str | None = None
    mock_llm: bool | None = None
    max_retries: int | None = None
    memory_window: int | None = None
